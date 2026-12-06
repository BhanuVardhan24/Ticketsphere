output "github_actions_role_arn" {
  description = "IAM role assumed by GitHub Actions"

  value = aws_iam_role.github_actions.arn
}

output "github_oidc_provider_arn" {
  description = "GitHub OIDC identity provider"

  value = data.aws_iam_openid_connect_provider.github.arn
}

output "trusted_github_subject" {
  description = "GitHub identity permitted to assume the role"

  value = var.github_oidc_subject
}