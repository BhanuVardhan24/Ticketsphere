locals {
  project      = "ticketsphere"
  cluster_name = "ticketsphere-mumbai"

  vpc_cidr = "10.50.0.0/16"

  operator_cidr = "65.0.49.0/32"

  availability_zones = {
    a = "ap-south-1a"
    b = "ap-south-1b"
  }

  public_subnets = {
    a = "10.50.0.0/24"
    b = "10.50.1.0/24"
  }

  app_subnets = {
    a = "10.50.16.0/20"
    b = "10.50.32.0/20"
  }

  database_subnets = {
    a = "10.50.48.0/24"
    b = "10.50.49.0/24"
  }
}