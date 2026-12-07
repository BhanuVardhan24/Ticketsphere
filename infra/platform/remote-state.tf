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

  cluster_name = data.terraform_remote_state.eks.outputs.cluster_name

  cluster_version = data.terraform_remote_state.eks.outputs.cluster_version

  vpc_id = data.terraform_remote_state.eks.outputs.vpc_id

  controllers = {
    alb = {
      namespace       = "kube-system"
      service_account = "aws-load-balancer-controller"
    }

    ebs = {
      namespace       = "kube-system"
      service_account = "ebs-csi-controller-sa"
    }
  }
}