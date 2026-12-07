resource "aws_eks_cluster" "main" {
  name = local.cluster_name

  role_arn = aws_iam_role.cluster.arn

  bootstrap_self_managed_addons = false

  access_config {
    authentication_mode = "API"

    bootstrap_cluster_creator_admin_permissions = true
  }

  vpc_config {
    subnet_ids = [
      aws_subnet.app["a"].id,
      aws_subnet.app["b"].id
    ]

    endpoint_private_access = true
    endpoint_public_access  = true

    public_access_cidrs = [
      local.operator_cidr
    ]
  }

  kubernetes_network_config {
    ip_family = "ipv4"
  }

  tags = {
    Name = local.cluster_name
  }

  depends_on = [
    aws_iam_role_policy_attachment.cluster,
    aws_route.app_internet,
    aws_route.public_internet,
    aws_route_table_association.app,
    aws_route_table_association.public
  ]
}