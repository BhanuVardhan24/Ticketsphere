locals {
  workload_identities = {
    api = {
      namespace       = "ticketsphere"
      service_account = "ticketsphere-api"
    }

    worker = {
      namespace       = "ticketsphere"
      service_account = "ticketsphere-worker"
    }

    external-secrets = {
      namespace       = "external-secrets"
      service_account = "external-secrets"
    }
  }
}

resource "aws_iam_role" "workload" {
  for_each = local.workload_identities

  name = "${local.project}-${each.key}-pod-role"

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
            "aws:RequestTag/kubernetes-namespace"       = each.value.namespace
            "aws:RequestTag/kubernetes-service-account" = each.value.service_account
            "aws:RequestTag/eks-cluster-name"           = local.cluster_name
          }
        }
      }
    ]
  })
}

resource "aws_iam_role_policy" "api" {
  name = "ticketsphere-send-payments"

  role = aws_iam_role.workload["api"].id

  policy = jsonencode({
    Version = "2012-10-17"

    Statement = [
      {
        Effect = "Allow"

        Action = [
          "sqs:SendMessage",
          "sqs:GetQueueUrl",
          "sqs:GetQueueAttributes"
        ]

        Resource = aws_sqs_queue.payments.arn
      }
    ]
  })
}

resource "aws_iam_role_policy" "worker" {
  name = "ticketsphere-process-payments"

  role = aws_iam_role.workload["worker"].id

  policy = jsonencode({
    Version = "2012-10-17"

    Statement = [
      {
        Effect = "Allow"

        Action = [
          "sqs:ReceiveMessage",
          "sqs:DeleteMessage",
          "sqs:ChangeMessageVisibility",
          "sqs:GetQueueAttributes",
          "sqs:GetQueueUrl"
        ]

        Resource = aws_sqs_queue.payments.arn
      }
    ]
  })
}

resource "aws_iam_role_policy" "external_secrets" {
  name = "ticketsphere-read-runtime-secret"

  role = aws_iam_role.workload["external-secrets"].id

  policy = jsonencode({
    Version = "2012-10-17"

    Statement = [
      {
        Effect = "Allow"

        Action = [
          "secretsmanager:GetSecretValue",
          "secretsmanager:DescribeSecret"
        ]

        Resource = aws_secretsmanager_secret.runtime.arn
      }
    ]
  })
}

resource "aws_eks_pod_identity_association" "workload" {
  for_each = local.workload_identities

  cluster_name = local.cluster_name

  namespace = each.value.namespace

  service_account = each.value.service_account

  role_arn = aws_iam_role.workload[each.key].arn
}