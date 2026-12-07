resource "aws_secretsmanager_secret" "runtime" {
  name = "ticketsphere/v1/runtime"

  description = "TicketSphere application runtime configuration"

  recovery_window_in_days = 0

  tags = {
    Name = "ticketsphere-runtime"
  }
}