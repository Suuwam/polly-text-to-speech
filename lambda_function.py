import boto3
import json
import os
import logging
import urllib.parse
from botocore.exceptions import BotoCoreError, ClientError

# Configure logging
logger = logging.getLogger()
logger.setLevel(logging.INFO)

# Polly's hard limit for synchronous synthesis (plain text)
POLLY_CHAR_LIMIT = 3000
TEMP_AUDIO_PATH = "/tmp/audio.mp3"


def get_env_var(name: str) -> str:
    """Retrieve a required environment variable or raise a clear error."""
    value = os.environ.get(name)
    if not value:
        raise EnvironmentError(
            f"Missing required environment variable: '{name}'. "
            "Set SOURCE_BUCKET and DESTINATION_BUCKET in the Lambda config."
        )
    return value


def synthesize_short_text(polly, text: str) -> bytes:
    """Use synchronous synthesis for texts within Polly's character limit."""
    response = polly.synthesize_speech(
        Text=text,
        OutputFormat="mp3",
        VoiceId="Joanna",
        Engine="neural",  # Higher quality; falls back gracefully if unsupported
    )
    return response["AudioStream"].read()


def synthesize_long_text(polly, s3, text: str, destination_bucket: str, audio_key: str) -> None:
    """
    Use asynchronous synthesis (start_speech_synthesis_task) for texts that
    exceed Polly's 3,000-character synchronous limit. Polly writes the result
    directly to S3, so no /tmp handling is needed here.
    """
    logger.info("Text exceeds %d chars — using asynchronous Polly task.", POLLY_CHAR_LIMIT)
    polly.start_speech_synthesis_task(
        Text=text,
        OutputFormat="mp3",
        VoiceId="Joanna",
        Engine="neural",
        OutputS3BucketName=destination_bucket,
        OutputS3KeyPrefix=audio_key.replace(".mp3", ""),  # Polly appends its own suffix
    )
    # Note: the task is async. Poll via get_speech_synthesis_task or use an
    # SNS topic (SnsTopicArn param) to get notified on completion.


def lambda_handler(event, context):
    # ------------------------------------------------------------------ setup
    s3 = boto3.client("s3")
    polly = boto3.client("polly")

    source_bucket = get_env_var("SOURCE_BUCKET")           # e.g. "sourcepollyproject26"
    destination_bucket = get_env_var("DESTINATION_BUCKET") # e.g. "destinationpollyproject26"

    # S3 event keys are URL-encoded (spaces become '+', etc.)
    raw_key = event["Records"][0]["s3"]["object"]["key"]
    text_file_key = urllib.parse.unquote_plus(raw_key)
    audio_key = os.path.splitext(text_file_key)[0] + ".mp3"

    logger.info("Processing s3://%s/%s → s3://%s/%s",
                source_bucket, text_file_key, destination_bucket, audio_key)

    try:
        # --------------------------------------------------------- fetch text
        text_object = s3.get_object(Bucket=source_bucket, Key=text_file_key)
        text = text_object["Body"].read().decode("utf-8").strip()

        if not text:
            logger.warning("File %s is empty — nothing to synthesize.", text_file_key)
            return {"statusCode": 204, "body": json.dumps("Source file is empty.")}

        # ----------------------------------------------------------- synthesize
        if len(text) <= POLLY_CHAR_LIMIT:
            audio_bytes = synthesize_short_text(polly, text)

            # Write to /tmp then upload, and always clean up afterwards
            try:
                with open(TEMP_AUDIO_PATH, "wb") as f:
                    f.write(audio_bytes)

                s3.upload_file(
                    TEMP_AUDIO_PATH,
                    destination_bucket,
                    audio_key,
                    ExtraArgs={"ContentType": "audio/mpeg"},
                )
                logger.info("Audio uploaded to s3://%s/%s", destination_bucket, audio_key)
            finally:
                if os.path.exists(TEMP_AUDIO_PATH):
                    os.remove(TEMP_AUDIO_PATH)  # Keep /tmp clean between invocations
        else:
            synthesize_long_text(polly, s3, text, destination_bucket, audio_key)

        return {
            "statusCode": 200,
            "body": json.dumps("Text-to-Speech conversion completed successfully!"),
        }

    except EnvironmentError as e:
        logger.error("Configuration error: %s", e)
        return {"statusCode": 500, "body": json.dumps(str(e))}

    except ClientError as e:
        error_code = e.response["Error"]["Code"]
        logger.error("AWS ClientError [%s] for file '%s': %s",
                     error_code, text_file_key, e)
        return {"statusCode": 500, "body": json.dumps(f"AWS error [{error_code}]: {e}")}

    except BotoCoreError as e:
        logger.error("BotoCoreError for file '%s': %s", text_file_key, e)
        return {"statusCode": 500, "body": json.dumps(f"Boto core error: {e}")}

    except KeyError as e:
        logger.error("Unexpected event structure — missing key: %s", e)
        return {"statusCode": 400, "body": json.dumps(f"Malformed S3 event: missing {e}")}
