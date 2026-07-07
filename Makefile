.PHONY: up down restart logs build clean rebuild shell test

# Start the application
up:
	docker-compose up -d

# Stop the application
down:
	docker-compose down

# Restart the application
restart:
	docker-compose restart

# View container logs (follow mode)
logs:
	docker-compose logs -f

# View recent logs (last 100 lines)
logs-tail:
	docker-compose logs --tail=100

# Rebuild the Docker image
build:
	docker-compose build

# Rebuild and start
rebuild:
	docker-compose up -d --build

# Clean up containers, networks, and volumes
clean:
	docker-compose down -v

# Open a shell in the running container
shell:
	docker-compose exec app /bin/bash

# Show container status
status:
	docker-compose ps

# Run the application in foreground (useful for debugging)
run:
	docker-compose up

# Stop and remove everything (containers, networks, volumes, images)
clean-all:
	docker-compose down -v --rmi all

# Show help
help:
	@echo "Available commands:"
	@echo "  make up          - Start the application in detached mode"
	@echo "  make down        - Stop the application"
	@echo "  make restart     - Restart the application"
	@echo "  make logs        - View container logs (follow mode)"
	@echo "  make logs-tail   - View last 100 lines of logs"
	@echo "  make build       - Rebuild the Docker image"
	@echo "  make rebuild     - Rebuild and start the application"
	@echo "  make clean       - Stop and remove containers, networks, volumes"
	@echo "  make clean-all   - Remove everything including images"
	@echo "  make shell       - Open bash shell in running container"
	@echo "  make status      - Show container status"
	@echo "  make run         - Run application in foreground"
	@echo "  make help        - Show this help message"
