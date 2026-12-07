resource "aws_eks_node_group" "workers" {
  cluster_name = aws_eks_cluster.main.name

  node_group_name = "${local.project}-workers"

  node_role_arn = aws_iam_role.nodes.arn

  subnet_ids = [
    aws_subnet.app["a"].id,
    aws_subnet.app["b"].id
  ]

  instance_types = [
    "t3.large"
  ]

  capacity_type = "ON_DEMAND"

  ami_type = "AL2023_x86_64_STANDARD"

  disk_size = 30

  scaling_config {
    min_size     = 2
    desired_size = 2
    max_size     = 4
  }

  update_config {
    max_unavailable = 1
  }

  labels = {
    workload = "general"
    project  = "ticketsphere"
  }

  tags = {
    Name = "${local.project}-workers"
  }

  depends_on = [
    aws_iam_role_policy_attachment.nodes,
    aws_eks_addon.vpc_cni,
    aws_eks_addon.kube_proxy
  ]
}