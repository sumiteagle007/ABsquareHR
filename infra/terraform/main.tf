locals {
  name_prefix = "${var.project_name}-${var.environment}"
  celery_queues = {
    critical-payroll = {
      queue_name    = "critical_payroll"
      cpu           = 1024
      memory        = 2048
      desired_count = 2
      concurrency   = 4
    }
    pdf-exports = {
      queue_name    = "pdf_exports"
      cpu           = 512
      memory        = 1024
      desired_count = 2
      concurrency   = 4
    }
    notifications = {
      queue_name    = "notifications"
      cpu           = 256
      memory        = 512
      desired_count = 2
      concurrency   = 8
    }
    bulk-imports = {
      queue_name    = "bulk_imports"
      cpu           = 1024
      memory        = 2048
      desired_count = 1
      concurrency   = 2
    }
  }
}

data "aws_caller_identity" "current" {}

# ---------------------------------------------------------------------------
# 1. Customer-Managed KMS Key (Automatic Annual Rotation)
# ---------------------------------------------------------------------------
resource "aws_kms_key" "cmk" {
  description             = "${local.name_prefix} envelope encryption key (RDS, S3, Redis, Logs)"
  deletion_window_in_days = 30
  enable_key_rotation     = true
}

resource "aws_kms_alias" "cmk" {
  name          = "alias/${local.name_prefix}-cmk"
  target_key_id = aws_kms_key.cmk.key_id
}

# ---------------------------------------------------------------------------
# 2. Multi-AZ VPC (Public ALB, Private ECS App, Isolated RDS/Redis Data)
# ---------------------------------------------------------------------------
resource "aws_vpc" "main" {
  cidr_block           = var.vpc_cidr
  enable_dns_hostnames = true
  enable_dns_support   = true

  tags = { Name = "${local.name_prefix}-vpc" }
}

resource "aws_internet_gateway" "igw" {
  vpc_id = aws_vpc.main.id
  tags   = { Name = "${local.name_prefix}-igw" }
}

resource "aws_subnet" "public" {
  count                   = length(var.availability_zones)
  vpc_id                  = aws_vpc.main.id
  availability_zone       = var.availability_zones[count.index]
  cidr_block              = cidrsubnet(var.vpc_cidr, 4, count.index)
  map_public_ip_on_launch = false

  tags = { Name = "${local.name_prefix}-public-${var.availability_zones[count.index]}" }
}

resource "aws_subnet" "private_app" {
  count             = length(var.availability_zones)
  vpc_id            = aws_vpc.main.id
  availability_zone = var.availability_zones[count.index]
  cidr_block        = cidrsubnet(var.vpc_cidr, 4, count.index + 4)

  tags = { Name = "${local.name_prefix}-private-app-${var.availability_zones[count.index]}" }
}

resource "aws_subnet" "isolated_data" {
  count             = length(var.availability_zones)
  vpc_id            = aws_vpc.main.id
  availability_zone = var.availability_zones[count.index]
  cidr_block        = cidrsubnet(var.vpc_cidr, 4, count.index + 8)

  tags = { Name = "${local.name_prefix}-isolated-data-${var.availability_zones[count.index]}" }
}

resource "aws_eip" "nat" {
  domain = "vpc"
  tags   = { Name = "${local.name_prefix}-nat-eip" }
}

resource "aws_nat_gateway" "main" {
  allocation_id = aws_eip.nat.id
  subnet_id     = aws_subnet.public[0].id
  depends_on    = [aws_internet_gateway.igw]
  tags          = { Name = "${local.name_prefix}-nat" }
}

resource "aws_route_table" "public" {
  vpc_id = aws_vpc.main.id
  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.igw.id
  }
}

resource "aws_route_table_association" "public" {
  count          = length(aws_subnet.public)
  subnet_id      = aws_subnet.public[count.index].id
  route_table_id = aws_route_table.public.id
}

resource "aws_route_table" "private_app" {
  vpc_id = aws_vpc.main.id
  route {
    cidr_block     = "0.0.0.0/0"
    nat_gateway_id = aws_nat_gateway.main.id
  }
}

resource "aws_route_table_association" "private_app" {
  count          = length(aws_subnet.private_app)
  subnet_id      = aws_subnet.private_app[count.index].id
  route_table_id = aws_route_table.private_app.id
}

# ---------------------------------------------------------------------------
# 3. Security Groups (Zero Direct Internet Ingress to App or Data Tiers)
# ---------------------------------------------------------------------------
resource "aws_security_group" "alb" {
  name        = "${local.name_prefix}-alb-sg"
  description = "HTTPS ingress to Application Load Balancer"
  vpc_id      = aws_vpc.main.id

  ingress {
    description = "HTTP to HTTPS Redirect"
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  ingress {
    description = "TLS 1.3 HTTPS"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_security_group" "ecs_tasks" {
  name        = "${local.name_prefix}-ecs-tasks-sg"
  description = "Private ECS Fargate API, Web, Migrator, and Celery Workers"
  vpc_id      = aws_vpc.main.id

  ingress {
    description     = "ALB to FastAPI"
    from_port       = 8000
    to_port         = 8000
    protocol        = "tcp"
    security_groups = [aws_security_group.alb.id]
  }

  ingress {
    description     = "ALB to Next.js Web"
    from_port       = 3000
    to_port         = 3000
    protocol        = "tcp"
    security_groups = [aws_security_group.alb.id]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_security_group" "postgres" {
  name        = "${local.name_prefix}-postgres-sg"
  description = "Isolated PostgreSQL 16 ingress solely from ECS tasks"
  vpc_id      = aws_vpc.main.id

  ingress {
    description     = "PostgreSQL from ECS Fargate"
    from_port       = 5432
    to_port         = 5432
    protocol        = "tcp"
    security_groups = [aws_security_group.ecs_tasks.id]
  }
}

resource "aws_security_group" "redis" {
  name        = "${local.name_prefix}-redis-sg"
  description = "Isolated Redis 7 TLS ingress solely from ECS tasks"
  vpc_id      = aws_vpc.main.id

  ingress {
    description     = "Redis TLS from ECS Fargate"
    from_port       = 6379
    to_port         = 6379
    protocol        = "tcp"
    security_groups = [aws_security_group.ecs_tasks.id]
  }
}

# ---------------------------------------------------------------------------
# 4. Private Tenant Vault S3 Bucket (100% Public Access Blocked + SSE-KMS)
# ---------------------------------------------------------------------------
resource "aws_s3_bucket" "tenant_vault" {
  bucket = "${local.name_prefix}-tenant-vault-${data.aws_caller_identity.current.account_id}"
}

resource "aws_s3_bucket_public_access_block" "tenant_vault" {
  bucket                  = aws_s3_bucket.tenant_vault.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_versioning" "tenant_vault" {
  bucket = aws_s3_bucket.tenant_vault.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "tenant_vault" {
  bucket = aws_s3_bucket.tenant_vault.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = aws_kms_key.cmk.arn
    }
    bucket_key_enabled = true
  }
}

# ---------------------------------------------------------------------------
# 5. Multi-AZ RDS PostgreSQL 16 (FORCE RLS + PITR 35-Day Retention)
# ---------------------------------------------------------------------------
resource "aws_db_subnet_group" "postgres" {
  name       = "${local.name_prefix}-pg-subnets"
  subnet_ids = aws_subnet.isolated_data[*].id
}

resource "aws_db_instance" "postgres" {
  identifier                          = "${local.name_prefix}-pg16"
  engine                              = "postgres"
  engine_version                      = "16.4"
  instance_class                      = var.rds_instance_class
  allocated_storage                   = 100
  max_allocated_storage               = 500
  storage_type                        = "gp3"
  storage_encrypted                   = true
  kms_key_id                          = aws_kms_key.cmk.arn
  db_name                             = "absquarehr"
  username                            = "absquarehr_dba_bootstrap"
  manage_master_user_password         = true
  master_user_secret_kms_key_id       = aws_kms_key.cmk.key_id
  multi_az                            = true
  publicly_accessible                 = false
  db_subnet_group_name                = aws_db_subnet_group.postgres.name
  vpc_security_group_ids              = [aws_security_group.postgres.id]
  backup_retention_period             = 35
  deletion_protection                 = true
  skip_final_snapshot                 = false
  final_snapshot_identifier           = "${local.name_prefix}-pg16-final"
  iam_database_authentication_enabled = true
  performance_insights_enabled        = true
  performance_insights_kms_key_id     = aws_kms_key.cmk.arn
}

# ---------------------------------------------------------------------------
# 6. ElastiCache Redis 7 (Celery Broker + <1s JWT Denylist)
# ---------------------------------------------------------------------------
resource "aws_elasticache_subnet_group" "redis" {
  name       = "${local.name_prefix}-redis-subnets"
  subnet_ids = aws_subnet.isolated_data[*].id
}

resource "aws_elasticache_replication_group" "redis" {
  replication_group_id       = "${local.name_prefix}-redis"
  description                = "ABsquareHR Celery broker & sub-second JWT revocation store"
  engine                     = "redis"
  engine_version             = "7.1"
  node_type                  = var.redis_node_type
  num_cache_clusters         = 2
  port                       = 6379
  subnet_group_name          = aws_elasticache_subnet_group.redis.name
  security_group_ids         = [aws_security_group.redis.id]
  at_rest_encryption_enabled = true
  kms_key_id                 = aws_kms_key.cmk.arn
  transit_encryption_enabled = true
  automatic_failover_enabled = true
  multi_az_enabled           = true
}

# ---------------------------------------------------------------------------
# 7. ECS Fargate Cluster, IAM Roles, Pre-Deploy Migrator & 4 Celery Queues
# ---------------------------------------------------------------------------
resource "aws_cloudwatch_log_group" "ecs" {
  name              = "/ecs/${local.name_prefix}"
  retention_in_days = 90
}

resource "aws_ecs_cluster" "main" {
  name = "${local.name_prefix}-cluster"

  setting {
    name  = "containerInsights"
    value = "enabled"
  }
}

data "aws_iam_policy_document" "ecs_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["ecs-tasks.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "ecs_execution" {
  name               = "${local.name_prefix}-ecs-exec-role"
  assume_role_policy = data.aws_iam_policy_document.ecs_assume.json
}

resource "aws_iam_role_policy_attachment" "ecs_execution_managed" {
  role       = aws_iam_role.ecs_execution.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}

data "aws_iam_policy_document" "ecs_secrets_read" {
  statement {
    actions = ["secretsmanager:GetSecretValue"]
    resources = [
      var.app_db_secret_arn,
      var.migrator_db_secret_arn,
      var.jwt_secret_arn,
      var.envelope_encryption_secret_arn,
    ]
  }
  statement {
    actions   = ["kms:Decrypt"]
    resources = [aws_kms_key.cmk.arn]
  }
}

resource "aws_iam_role_policy" "ecs_execution_secrets" {
  name   = "${local.name_prefix}-ecs-secrets"
  role   = aws_iam_role.ecs_execution.id
  policy = data.aws_iam_policy_document.ecs_secrets_read.json
}

resource "aws_iam_role" "ecs_app_task" {
  name               = "${local.name_prefix}-ecs-app-task-role"
  assume_role_policy = data.aws_iam_policy_document.ecs_assume.json
}

data "aws_iam_policy_document" "tenant_vault_access" {
  statement {
    actions = [
      "s3:GetObject",
      "s3:PutObject",
      "s3:DeleteObject",
    ]
    resources = ["${aws_s3_bucket.tenant_vault.arn}/tenants/*"]
  }
  statement {
    actions = [
      "kms:Decrypt",
      "kms:GenerateDataKey",
    ]
    resources = [aws_kms_key.cmk.arn]
  }
}

resource "aws_iam_role_policy" "ecs_app_s3" {
  name   = "${local.name_prefix}-tenant-vault-s3"
  role   = aws_iam_role.ecs_app_task.id
  policy = data.aws_iam_policy_document.tenant_vault_access.json
}

# Dedicated Pre-Deploy One-Off Alembic Migrator Task (uses absquarehr_migrator secret)
resource "aws_ecs_task_definition" "pre_deploy_migrator" {
  family                   = "${local.name_prefix}-pre-deploy-alembic"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = "512"
  memory                   = "1024"
  execution_role_arn       = aws_iam_role.ecs_execution.arn
  task_role_arn            = aws_iam_role.ecs_app_task.arn

  container_definitions = jsonencode([
    {
      name      = "alembic-migrator"
      image     = var.api_image_uri
      essential = true
      command   = ["/app/.venv/bin/alembic", "upgrade", "head"]
      environment = [
        { name = "APP_ENV", value = var.environment }
      ]
      secrets = [
        { name = "DATABASE_URL", valueFrom = var.migrator_db_secret_arn },
        { name = "JWT_SECRET_KEY", valueFrom = var.jwt_secret_arn },
        { name = "ENVELOPE_ENCRYPTION_KEY", valueFrom = var.envelope_encryption_secret_arn }
      ]
      logConfiguration = {
        logDriver = "awslogs"
        options = {
          awslogs-group         = aws_cloudwatch_log_group.ecs.name
          awslogs-region        = var.aws_region
          awslogs-stream-prefix = "alembic-migrator"
        }
      }
    }
  ])
}

# FastAPI Runtime Task Definition (strictly uses non-owner absquarehr_app FORCE RLS role)
resource "aws_ecs_task_definition" "api" {
  family                   = "${local.name_prefix}-api"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = "1024"
  memory                   = "2048"
  execution_role_arn       = aws_iam_role.ecs_execution.arn
  task_role_arn            = aws_iam_role.ecs_app_task.arn

  container_definitions = jsonencode([
    {
      name      = "absquarehr-api"
      image     = var.api_image_uri
      essential = true
      portMappings = [
        { containerPort = 8000, hostPort = 8000, protocol = "tcp" }
      ]
      environment = [
        { name = "APP_ENV", value = var.environment },
        { name = "AWS_REGION", value = var.aws_region },
        { name = "S3_VAULT_BUCKET", value = aws_s3_bucket.tenant_vault.bucket },
        {
          name  = "REDIS_URL"
          value = "rediss://${aws_elasticache_replication_group.redis.primary_endpoint_address}:6379/0?ssl_cert_reqs=CERT_REQUIRED"
        },
        {
          name  = "CELERY_BROKER_URL"
          value = "rediss://${aws_elasticache_replication_group.redis.primary_endpoint_address}:6379/1?ssl_cert_reqs=CERT_REQUIRED"
        }
      ]
      secrets = [
        { name = "DATABASE_URL", valueFrom = var.app_db_secret_arn },
        { name = "JWT_SECRET_KEY", valueFrom = var.jwt_secret_arn },
        { name = "ENVELOPE_ENCRYPTION_KEY", valueFrom = var.envelope_encryption_secret_arn }
      ]
      logConfiguration = {
        logDriver = "awslogs"
        options = {
          awslogs-group         = aws_cloudwatch_log_group.ecs.name
          awslogs-region        = var.aws_region
          awslogs-stream-prefix = "api"
        }
      }
    }
  ])
}

# Next.js Web Task Definition
resource "aws_ecs_task_definition" "web" {
  family                   = "${local.name_prefix}-web"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = "512"
  memory                   = "1024"
  execution_role_arn       = aws_iam_role.ecs_execution.arn

  container_definitions = jsonencode([
    {
      name      = "absquarehr-web"
      image     = var.web_image_uri
      essential = true
      portMappings = [
        { containerPort = 3000, hostPort = 3000, protocol = "tcp" }
      ]
      logConfiguration = {
        logDriver = "awslogs"
        options = {
          awslogs-group         = aws_cloudwatch_log_group.ecs.name
          awslogs-region        = var.aws_region
          awslogs-stream-prefix = "web"
        }
      }
    }
  ])
}

# 4 Isolated Celery Queue Worker Task Definitions & ECS Services (BUG-012 Architecture Guarantee)
resource "aws_ecs_task_definition" "celery_worker" {
  for_each                 = local.celery_queues
  family                   = "${local.name_prefix}-worker-${each.key}"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = tostring(each.value.cpu)
  memory                   = tostring(each.value.memory)
  execution_role_arn       = aws_iam_role.ecs_execution.arn
  task_role_arn            = aws_iam_role.ecs_app_task.arn

  container_definitions = jsonencode([
    {
      name      = "celery-${each.key}"
      image     = var.api_image_uri
      essential = true
      command = [
        "/app/.venv/bin/celery",
        "-A",
        "src.core.celery_app:celery_app",
        "worker",
        "-Q",
        each.value.queue_name,
        "--concurrency=${each.value.concurrency}",
        "--loglevel=INFO"
      ]
      environment = [
        { name = "APP_ENV", value = var.environment },
        { name = "AWS_REGION", value = var.aws_region },
        { name = "S3_VAULT_BUCKET", value = aws_s3_bucket.tenant_vault.bucket },
        {
          name  = "REDIS_URL"
          value = "rediss://${aws_elasticache_replication_group.redis.primary_endpoint_address}:6379/0?ssl_cert_reqs=CERT_REQUIRED"
        },
        {
          name  = "CELERY_BROKER_URL"
          value = "rediss://${aws_elasticache_replication_group.redis.primary_endpoint_address}:6379/1?ssl_cert_reqs=CERT_REQUIRED"
        }
      ]
      secrets = [
        { name = "DATABASE_URL", valueFrom = var.app_db_secret_arn },
        { name = "JWT_SECRET_KEY", valueFrom = var.jwt_secret_arn },
        { name = "ENVELOPE_ENCRYPTION_KEY", valueFrom = var.envelope_encryption_secret_arn }
      ]
      logConfiguration = {
        logDriver = "awslogs"
        options = {
          awslogs-group         = aws_cloudwatch_log_group.ecs.name
          awslogs-region        = var.aws_region
          awslogs-stream-prefix = "worker-${each.key}"
        }
      }
    }
  ])
}

resource "aws_lb" "public" {
  name                       = "${local.name_prefix}-alb"
  internal                   = false
  load_balancer_type         = "application"
  security_groups            = [aws_security_group.alb.id]
  subnets                    = aws_subnet.public[*].id
  drop_invalid_header_fields = true
}

resource "aws_lb_target_group" "api" {
  name        = "${local.name_prefix}-api-tg"
  port        = 8000
  protocol    = "HTTP"
  vpc_id      = aws_vpc.main.id
  target_type = "ip"

  health_check {
    path                = "/health"
    healthy_threshold   = 2
    unhealthy_threshold = 3
    timeout             = 5
    interval            = 30
    matcher             = "200"
  }
}

resource "aws_lb_target_group" "web" {
  name        = "${local.name_prefix}-web-tg"
  port        = 3000
  protocol    = "HTTP"
  vpc_id      = aws_vpc.main.id
  target_type = "ip"

  health_check {
    path                = "/"
    healthy_threshold   = 2
    unhealthy_threshold = 3
    timeout             = 5
    interval            = 30
    matcher             = "200-399"
  }
}

resource "aws_lb_listener" "http_redirect" {
  load_balancer_arn = aws_lb.public.arn
  port              = 80
  protocol          = "HTTP"

  default_action {
    type = "redirect"

    redirect {
      port        = "443"
      protocol    = "HTTPS"
      status_code = "HTTP_301"
    }
  }
}

resource "aws_lb_listener" "https" {
  load_balancer_arn = aws_lb.public.arn
  port              = 443
  protocol          = "HTTPS"
  ssl_policy        = "ELBSecurityPolicy-TLS13-1-2-2021-06"
  certificate_arn   = var.acm_certificate_arn

  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.web.arn
  }
}

resource "aws_lb_listener_rule" "api_routing" {
  listener_arn = aws_lb_listener.https.arn
  priority     = 10

  action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.api.arn
  }

  condition {
    path_pattern {
      values = ["/api/*", "/health", "/openapi.json"]
    }
  }
}

resource "aws_ecs_service" "api" {
  name            = "${local.name_prefix}-api"
  cluster         = aws_ecs_cluster.main.id
  task_definition = aws_ecs_task_definition.api.arn
  desired_count   = 2
  launch_type     = "FARGATE"

  load_balancer {
    target_group_arn = aws_lb_target_group.api.arn
    container_name   = "absquarehr-api"
    container_port   = 8000
  }

  network_configuration {
    subnets          = aws_subnet.private_app[*].id
    security_groups  = [aws_security_group.ecs_tasks.id]
    assign_public_ip = false
  }

  depends_on = [aws_lb_listener.https]
}

resource "aws_ecs_service" "web" {
  name            = "${local.name_prefix}-web"
  cluster         = aws_ecs_cluster.main.id
  task_definition = aws_ecs_task_definition.web.arn
  desired_count   = 2
  launch_type     = "FARGATE"

  load_balancer {
    target_group_arn = aws_lb_target_group.web.arn
    container_name   = "absquarehr-web"
    container_port   = 3000
  }

  network_configuration {
    subnets          = aws_subnet.private_app[*].id
    security_groups  = [aws_security_group.ecs_tasks.id]
    assign_public_ip = false
  }

  depends_on = [aws_lb_listener.https]
}

resource "aws_ecs_service" "celery_worker" {
  for_each        = local.celery_queues
  name            = "${local.name_prefix}-worker-${each.key}"
  cluster         = aws_ecs_cluster.main.id
  task_definition = aws_ecs_task_definition.celery_worker[each.key].arn
  desired_count   = each.value.desired_count
  launch_type     = "FARGATE"

  network_configuration {
    subnets          = aws_subnet.private_app[*].id
    security_groups  = [aws_security_group.ecs_tasks.id]
    assign_public_ip = false
  }
}
