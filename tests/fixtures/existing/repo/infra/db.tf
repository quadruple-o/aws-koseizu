resource "aws_db_subnet_group" "main" {
  name       = "booking-prod"
  subnet_ids = aws_subnet.data[*].id
}

resource "aws_rds_cluster" "main" {
  cluster_identifier     = "booking-prod"
  engine                 = "aurora-postgresql"
  engine_version         = "16.4"
  database_name          = "booking"
  master_username        = "booking_admin"
  master_password        = var.db_password
  db_subnet_group_name   = aws_db_subnet_group.main.name
  vpc_security_group_ids = [aws_security_group.db.id]
}

resource "aws_rds_cluster_instance" "main" {
  count              = 2
  identifier         = "booking-prod-${count.index}"
  cluster_identifier = aws_rds_cluster.main.id
  engine             = aws_rds_cluster.main.engine
  instance_class     = "db.r6g.large"
  availability_zone  = local.azs[count.index]
}
