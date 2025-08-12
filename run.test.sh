#!/bin/sh
docker compose --profile test -f docker-compose.dev.yml build
docker compose --profile test -f docker-compose.dev.yml run --rm test