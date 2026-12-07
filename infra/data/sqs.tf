resource "aws_sqs_queue" "payment_dlq" {
  name = "${local.project}-payments-dlq"

  message_retention_seconds = 1209600

  sqs_managed_sse_enabled = true

  tags = {
    Name = "${local.project}-payments-dlq"
  }
}

resource "aws_sqs_queue" "payments" {
  name = "${local.project}-payments"

  visibility_timeout_seconds = 60

  message_retention_seconds = 345600

  receive_wait_time_seconds = 20

  sqs_managed_sse_enabled = true

  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.payment_dlq.arn
    maxReceiveCount     = 3
  })

  tags = {
    Name = "${local.project}-payments"
  }
}

resource "aws_sqs_queue_redrive_allow_policy" "payment_dlq" {
  queue_url = aws_sqs_queue.payment_dlq.id

  redrive_allow_policy = jsonencode({
    redrivePermission = "byQueue"

    sourceQueueArns = [
      aws_sqs_queue.payments.arn
    ]
  })
}