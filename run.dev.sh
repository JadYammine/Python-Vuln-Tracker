#!/bin/sh
docker compose -f docker-compose.dev.yml --profile debug build
docker compose -f docker-compose.dev.yml --profile debug up