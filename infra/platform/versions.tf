terraform {
  required_version = ">= 1.10.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

provider "aws" {
  region = "ap-south-1"

  allowed_account_ids = [
    "453508536779"
  ]

  default_tags {
    tags = {
      Project     = "TicketSphere"
      Environment = "lab"
      ManagedBy   = "Terraform"
    }
  }
}