setup:
	pip install -r requirements.txt
	@echo "Creating .env file..."
	@cp .env.example .env

init-infra:
	cd infrastructure && terraform init && terraform apply -auto-approve

gen-config:
	python feature_store/feature_repo/generate_yaml.py

seed-data:
	python warehouse/seeds/generate_mock_data.py

apply-registry: gen-config
	cd feature_store/feature_repo && feast apply

create-dataset:
	python feature_store/scripts/create_training_dataset.py

# Full E2E Deployment Sequence
deploy-foundation: init-infra gen-config seed-data apply-registry
	@echo "Data Foundation Deployed & Seeded."

# Update Infrastructure with Lifecycle rules
update-infra:
	cd infrastructure && terraform apply -auto-approve

# Fast Retrieval Test
create-dataset-optimized:
	python feature_store/scripts/create_training_dataset.py

# Keep Redis Fresh (Run this via Cron/Airflow hourly)
refresh-online-store:
	python feature_store/scripts/materialize_incremental.py