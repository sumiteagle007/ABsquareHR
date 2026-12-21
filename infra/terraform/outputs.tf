output "aws_region" {
  description = "Primary AWS region enforcing Indian DPDP data residency."
  value       = var.aws_region
}

output "vpc_id" {
  description = "Multi-AZ VPC ID."
  value       = aws_vpc.main.id
}

output "kms_cmk_arn" {
  description = "Customer-managed KMS key ARN."
  value       = aws_kms_key.cmk.arn
}

output "tenant_vault_bucket_name" {
  description = "Private SSE-KMS S3 bucket storing tenant documents and export artifacts."
  value       = aws_s3_bucket.tenant_vault.bucket
}

output "rds_postgres_endpoint" {
  description = "Multi-AZ PostgreSQL 16 RDS endpoint."
  value       = aws_db_instance.postgres.endpoint
}

output "redis_primary_endpoint" {
  description = "ElastiCache Redis 7 TLS primary endpoint."
  value       = aws_elasticache_replication_group.redis.primary_endpoint_address
}

output "ecs_cluster_name" {
  description = "ECS Fargate cluster name."
  value       = aws_ecs_cluster.main.name
}

output "pre_deploy_migrator_task_definition_arn" {
  description = "Task definition ARN invoked via `aws ecs run-task` prior to API rolling deploy."
  value       = aws_ecs_task_definition.pre_deploy_migrator.arn
}

output "alb_dns_name" {
  description = "Public TLS 1.3 Application Load Balancer DNS endpoint."
  value       = aws_lb.public.dns_name
}

output "isolated_celery_worker_services" {
  description = "4 isolated Celery worker ECS service names preventing bulk imports from starving payroll."
  value       = { for k, svc in aws_ecs_service.celery_worker : k => svc.name }
}
