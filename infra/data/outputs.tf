output "postgres_host" {
  value = aws_db_instance.postgres.address
}

output "postgres_port" {
  value = aws_db_instance.postgres.port
}

output "postgres_database" {
  value = aws_db_instance.postgres.db_name
}

output "postgres_master_secret_arn" {
  value = aws_db_instance.postgres.master_user_secret[0].secret_arn
}

output "postgres_security_group_id" {
  value = aws_security_group.postgres.id
}

output "redis_host" {
  value = aws_elasticache_replication_group.redis.primary_endpoint_address
}

output "redis_url" {
  value = "rediss://${aws_elasticache_replication_group.redis.primary_endpoint_address}:6379/0"
}

output "redis_security_group_id" {
  value = aws_security_group.redis.id
}

output "payment_queue_url" {
  value = aws_sqs_queue.payments.url
}

output "payment_queue_arn" {
  value = aws_sqs_queue.payments.arn
}

output "payment_dlq_url" {
  value = aws_sqs_queue.payment_dlq.url
}

output "runtime_secret_arn" {
  value = aws_secretsmanager_secret.runtime.arn
}

output "runtime_secret_name" {
  value = aws_secretsmanager_secret.runtime.name
}

output "api_role_arn" {
  value = aws_iam_role.workload["api"].arn
}

output "worker_role_arn" {
  value = aws_iam_role.workload["worker"].arn
}

output "external_secrets_role_arn" {
  value = aws_iam_role.workload["external-secrets"].arn
}