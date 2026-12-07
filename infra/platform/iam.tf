resource "aws_iam_role" "controller" {
  for_each = local.controllers

  name = "${local.project}-${each.key}-controller-role"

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

resource "aws_iam_policy" "alb" {
  name = "${local.project}-alb-controller-policy"

  description = "AWS Load Balancer Controller permissions"

  policy = file("${path.module}/alb-iam-policy.json")
}

resource "aws_iam_role_policy_attachment" "alb" {
  role = aws_iam_role.controller["alb"].name

  policy_arn = aws_iam_policy.alb.arn
}

resource "aws_iam_role_policy_attachment" "ebs" {
  role = aws_iam_role.controller["ebs"].name

  policy_arn = "arn:aws:iam::aws:policy/AmazonEBSCSIDriverPolicyV2"
}

resource "aws_eks_pod_identity_association" "controller" {
  for_each = local.controllers

  cluster_name = local.cluster_name

  namespace = each.value.namespace

  service_account = each.value.service_account

  role_arn = aws_iam_role.controller[each.key].arn

  depends_on = [
    aws_iam_role_policy_attachment.alb,
    aws_iam_role_policy_attachment.ebs
  ]
}