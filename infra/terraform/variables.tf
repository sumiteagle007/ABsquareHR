variable "aws_region" {
  description = "Primary AWS region (pinned to ap-south-1 Mumbai for Indian DPDP data residency)."
  type        = string
  default     = "ap-south-1"

  validation {
    condition     = var.aws_region == "ap-south-1"
    error_message = "Indian tenant PII/Payroll primary region must remain ap-south-1 (Mumbai)."
  }
}

variable "environment" {
  description = "Deployment environment identifier (staging | prod)."
  type        = string
  default     = "prod"
}

variable "project_name" {
  description = "Resource naming prefix."
  type        = string
  default     = "absquarehr"
}

variable "vpc_cidr" {
  description = "CIDR block for the ABsquareHR VPC."
  type        = string
  default     = "10.50.0.0/16"
}

variable "availability_zones" {
  description = "Multi-AZ availability zones inside ap-south-1."
  type        = list(string)
  default     = ["ap-south-1a", "ap-south-1b"]
}

variable "api_image_uri" {
  description = "Immutable ECR image URI (with digest/tag) for apps/api (FastAPI + Alembic + Celery)."
  type        = string
}

variable "web_image_uri" {
  description = "Immutable ECR image URI (with digest/tag) for apps/web (Next.js standalone)."
  type        = string
}

variable "rds_instance_class" {
  description = "Multi-AZ PostgreSQL 16 RDS instance class."
  type        = string
  default     = "db.m6g.large"
}

variable "redis_node_type" {
  description = "ElastiCache Redis 7 node type."
  type        = string
  default     = "cache.t4g.medium"
}

variable "app_db_secret_arn" {
  description = "Secrets Manager ARN storing non-owner absquarehr_app (NOSUPERUSER NOBYPASSRLS) DATABASE_URL."
  type        = string
}

variable "migrator_db_secret_arn" {
  description = "Secrets Manager ARN storing DDL-owner absquarehr_migrator DATABASE_URL (used ONLY by pre-deploy Alembic task)."
  type        = string
}

variable "jwt_secret_arn" {
  description = "Secrets Manager ARN storing JWT_SECRET_KEY (>=32 bytes)."
  type        = string
}

variable "envelope_encryption_secret_arn" {
  description = "Secrets Manager ARN storing ENVELOPE_ENCRYPTION_KEY for PII vault encryption."
  type        = string
}

variable "acm_certificate_arn" {
  description = "ACM TLS 1.3 certificate ARN in ap-south-1 for the public Application Load Balancer."
  type        = string
}
