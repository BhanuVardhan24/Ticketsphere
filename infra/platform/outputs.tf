output "cluster_name" {
  value = local.cluster_name
}

output "vpc_id" {
  value = local.vpc_id
}

output "alb_controller_role_arn" {
  value = aws_iam_role.controller["alb"].arn
}

output "ebs_controller_role_arn" {
  value = aws_iam_role.controller["ebs"].arn
}

output "metrics_server_version" {
  value = aws_eks_addon.metrics.addon_version
}

output "ebs_csi_version" {
  value = aws_eks_addon.ebs.addon_version
}