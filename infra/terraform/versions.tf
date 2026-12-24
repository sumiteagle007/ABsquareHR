terraform {
  required_version = ">= 1.7.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.80"
    }
  }
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Product          = "ABsquareHR"
      Environment      = var.environment
      DataResidency    = "IN-ap-south-1"
      ManagedBy        = "Terraform"
      ComplianceDomain = "DPDP-2023-India-Payroll"
    }
  }
}
