resource "aws_elasticache_subnet_group" "redis" {
  name = "${local.project}-redis-subnets"

  subnet_ids = local.database_subnet_ids
}

resource "aws_elasticache_replication_group" "redis" {
  replication_group_id = "${local.project}-redis"

  description = "TicketSphere event catalog cache"

  engine         = "redis"
  engine_version = "7.1"

  node_type = "cache.t4g.micro"

  num_cache_clusters = 1

  port = 6379

  parameter_group_name = "default.redis7"

  subnet_group_name = aws_elasticache_subnet_group.redis.name

  security_group_ids = [
    aws_security_group.redis.id
  ]

  automatic_failover_enabled = false

  multi_az_enabled = false

  at_rest_encryption_enabled = true

  transit_encryption_enabled = true

  transit_encryption_mode = "required"

  apply_immediately = true

  tags = {
    Name = "${local.project}-redis"
  }
}