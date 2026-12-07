resource "aws_security_group" "postgres" {
  name = "${local.project}-postgres-sg"

  description = "PostgreSQL access from TicketSphere EKS"

  vpc_id = local.vpc_id

  tags = {
    Name = "${local.project}-postgres-sg"
  }
}

resource "aws_vpc_security_group_ingress_rule" "postgres_from_eks" {
  security_group_id = aws_security_group.postgres.id

  referenced_security_group_id = local.cluster_security_group_id

  ip_protocol = "tcp"

  from_port = 5432
  to_port   = 5432

  description = "PostgreSQL from EKS workers"
}

resource "aws_security_group" "redis" {
  name = "${local.project}-redis-sg"

  description = "Redis access from TicketSphere EKS"

  vpc_id = local.vpc_id

  tags = {
    Name = "${local.project}-redis-sg"
  }
}

resource "aws_vpc_security_group_ingress_rule" "redis_from_eks" {
  security_group_id = aws_security_group.redis.id

  referenced_security_group_id = local.cluster_security_group_id

  ip_protocol = "tcp"

  from_port = 6379
  to_port   = 6379

  description = "Redis from EKS workers"
}