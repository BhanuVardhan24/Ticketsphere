data "terraform_remote_state" "eks" {
  backend = "s3"

  config = {
    bucket = "ticketsphere-tfstate-453508536779-ap-south-1"

    key = "eks/terraform.tfstate"

    region = "ap-south-1"

    encrypt = true
  }
}

locals {
  project = "ticketsphere"

  vpc_id = data.terraform_remote_state.eks.outputs.vpc_id

  cluster_name = data.terraform_remote_state.eks.outputs.cluster_name

  database_subnet_ids = data.terraform_remote_state.eks.outputs.database_subnet_ids

  cluster_security_group_id = data.terraform_remote_state.eks.outputs.cluster_security_group_id
}