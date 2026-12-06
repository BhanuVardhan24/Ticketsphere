output "repository_name" {
  description = "TicketSphere ECR repository name"
  value       = aws_ecr_repository.api.name
}

output "repository_url" {
  description = "TicketSphere ECR repository URL"
  value       = aws_ecr_repository.api.repository_url
}

output "repository_arn" {
  description = "TicketSphere ECR repository ARN"
  value       = aws_ecr_repository.api.arn
}

output "registry_id" {
  description = "AWS ECR registry ID"
  value       = aws_ecr_repository.api.registry_id
}