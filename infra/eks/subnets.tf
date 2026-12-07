resource "aws_subnet" "public" {
  for_each = local.public_subnets

  vpc_id = aws_vpc.main.id

  cidr_block = each.value

  availability_zone = local.availability_zones[each.key]

  map_public_ip_on_launch = false

  tags = {
    Name = "${local.project}-public-${each.key}"

    "kubernetes.io/role/elb" = "1"

    "kubernetes.io/cluster/${local.cluster_name}" = "shared"
  }
}

resource "aws_subnet" "app" {
  for_each = local.app_subnets

  vpc_id = aws_vpc.main.id

  cidr_block = each.value

  availability_zone = local.availability_zones[each.key]

  map_public_ip_on_launch = false

  tags = {
    Name = "${local.project}-app-${each.key}"

    "kubernetes.io/role/internal-elb" = "1"

    "kubernetes.io/cluster/${local.cluster_name}" = "shared"
  }
}

resource "aws_subnet" "database" {
  for_each = local.database_subnets

  vpc_id = aws_vpc.main.id

  cidr_block = each.value

  availability_zone = local.availability_zones[each.key]

  map_public_ip_on_launch = false

  tags = {
    Name = "${local.project}-db-${each.key}"
  }
}