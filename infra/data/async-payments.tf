resource "aws_sqs_queue" "staging_payment_dlq" {
  name = "ticketsphere-staging-payments-dlq"

  message_retention_seconds = 1209600

  sqs_managed_sse_enabled = true
}

resource "aws_sqs_queue" "staging_payments" {
  name = "ticketsphere-staging-payments"

  visibility_timeout_seconds = 60

  message_retention_seconds = 345600

  receive_wait_time_seconds = 20

  sqs_managed_sse_enabled = true

  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.staging_payment_dlq.arn
    maxReceiveCount     = 3
  })
}

resource "aws_sqs_queue_redrive_allow_policy" "staging_dlq" {
  queue_url = aws_sqs_queue.staging_payment_dlq.id

  redrive_allow_policy = jsonencode({
    redrivePermission = "byQueue"

    sourceQueueArns = [
      aws_sqs_queue.staging_payments.arn
    ]
  })
}

locals {
  async_workloads = {
    production_dispatcher = {
      namespace       = "ticketsphere"
      service_account = "ticketsphere-dispatcher"
      role_name       = "ticketsphere-production-dispatcher"
      queue_arn       = aws_sqs_queue.payments.arn
      workload        = "dispatcher"
    }

    staging_dispatcher = {
      namespace       = "ticketsphere-staging"
      service_account = "ticketsphere-dispatcher"
      role_name       = "ticketsphere-staging-dispatcher"
      queue_arn       = aws_sqs_queue.staging_payments.arn
      workload        = "dispatcher"
    }

    staging_worker = {
      namespace       = "ticketsphere-staging"
      service_account = "ticketsphere-worker"
      role_name       = "ticketsphere-staging-worker"
      queue_arn       = aws_sqs_queue.staging_payments.arn
      workload        = "worker"
    }
  }
}

resource "aws_iam_role" "async_workload" {
  for_each = local.async_workloads

  name = each.value.role_name

  assume_role_policy = jsonencode({
    Version = "2012-10-17"

    Statement = [
      {
        Effect = "Allow"

        Principal = {
          Service = "pods.eks.amazonaws.com"
        }

        Action = [
          "sts:AssumeRole",
          "sts:TagSession"
        ]

        Condition = {
          StringEquals = {
            "aws:RequestTag/eks-cluster-name" = local.cluster_name

            "aws:RequestTag/kubernetes-namespace" = each.value.namespace

            "aws:RequestTag/kubernetes-service-account" = each.value.service_account
          }
        }
      }
    ]
  })
}

resource "aws_iam_role_policy" "async_workload" {
  for_each = local.async_workloads

  name = "ticketsphere-queue-access"

  role = aws_iam_role.async_workload[each.key].id

  policy = jsonencode({
    Version = "2012-10-17"

    Statement = [
      {
        Effect = "Allow"

        Action = each.value.workload == "dispatcher" ? [
          "sqs:SendMessage",
          "sqs:GetQueueAttributes"
          ] : [
          "sqs:ReceiveMessage",
          "sqs:DeleteMessage",
          "sqs:ChangeMessageVisibility",
          "sqs:GetQueueAttributes"
        ]

        Resource = each.value.queue_arn
      }
    ]
  })
}

resource "aws_eks_pod_identity_association" "async_workload" {
  for_each = local.async_workloads

  cluster_name = local.cluster_name

  namespace = each.value.namespace

  service_account = each.value.service_account

  role_arn = aws_iam_role.async_workload[each.key].arn

  depends_on = [
    aws_iam_role_policy.async_workload
  ]
}

output "staging_payment_queue_url" {
  value = aws_sqs_queue.staging_payments.url
}

output "staging_payment_dlq_url" {
  value = aws_sqs_queue.staging_payment_dlq.url
}