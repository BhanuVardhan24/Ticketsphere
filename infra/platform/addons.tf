data "aws_eks_addon_version" "ebs" {
  addon_name = "aws-ebs-csi-driver"

  kubernetes_version = local.cluster_version

  most_recent = true
}

data "aws_eks_addon_version" "metrics" {
  addon_name = "metrics-server"

  kubernetes_version = local.cluster_version

  most_recent = true
}

resource "aws_eks_addon" "ebs" {
  cluster_name = local.cluster_name

  addon_name = "aws-ebs-csi-driver"

  addon_version = data.aws_eks_addon_version.ebs.version

  resolve_conflicts_on_create = "OVERWRITE"

  resolve_conflicts_on_update = "PRESERVE"

  depends_on = [
    aws_eks_pod_identity_association.controller
  ]
}

resource "aws_eks_addon" "metrics" {
  cluster_name = local.cluster_name

  addon_name = "metrics-server"

  addon_version = data.aws_eks_addon_version.metrics.version

  resolve_conflicts_on_create = "OVERWRITE"

  resolve_conflicts_on_update = "PRESERVE"
}