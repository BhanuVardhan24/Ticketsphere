resource "aws_db_subnet_group" "postgres" {
  name = "${local.project}-postgres-subnets"

  subnet_ids = local.database_subnet_ids

  tags = {
    Name = "${local.project}-postgres-subnets"
  }
}

resource "aws_db_instance" "postgres" {
  identifier = "${local.project}-postgres"

  engine         = "postgres"
  engine_version = "17"

  instance_class = "db.t4g.micro"

  allocated_storage = 20
  storage_type      = "gp3"

  storage_encrypted = true

  db_name = "ticketsphere"

  username = "tsadmin"

  manage_master_user_password = true

  port = 5432

  db_subnet_group_name = aws_db_subnet_group.postgres.name

  vpc_security_group_ids = [
    aws_security_group.postgres.id
  ]

  publicly_accessible = false

  multi_az = false

  backup_retention_period = 3

  backup_window = "18:00-19:00"

  maintenance_window = "sun:20:00-sun:21:00"

  auto_minor_version_upgrade = true

  deletion_protection = false

  skip_final_snapshot = true

  copy_tags_to_snapshot = true

  apply_immediately = true

  tags = {
    Name = "${local.project}-postgres"
  }
}