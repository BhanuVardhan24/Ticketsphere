terraform {
  backend "s3" {
    bucket = "ticketsphere-tfstate-453508536779-ap-south-1"

    key = "platform/terraform.tfstate"

    region = "ap-south-1"

    encrypt      = true
    use_lockfile = true

    allowed_account_ids = [
      "453508536779"
    ]
  }
}