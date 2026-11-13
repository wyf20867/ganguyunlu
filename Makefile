# 甘谷云路 · 统一任务入口（Makefile 包装层）
#
# 真正执行逻辑在 scripts/dev/task.py —— 用 Python 实现，Windows / Linux / macOS 通用。
# 本文件只是给有 make 的环境（Linux / macOS / WSL / Git Bash）提供习惯用法的薄包装；
# 没有 make 时直接用：python scripts/dev/task.py <命令>
#
# 常用：
#   make setup     # 建库 + 灌演示数据
#   make test      # pytest 全量
#   make build     # 前端生产构建
#   make dev-api   # 本地起后端（8011）

PY := python
TASK := $(PY) scripts/dev/task.py

.PHONY: help install setup db-init db-seed test build dev-api dev-web smoke \
        eval-rag eval-metrics eval-agent degrade-check \
        docker-build docker-up docker-down clean tree

help:
	@$(TASK) --help

install:
	@$(TASK) install

setup:
	@$(TASK) setup

db-init:
	@$(TASK) db-init

db-seed:
	@$(TASK) db-seed

test:
	@$(TASK) test

build:
	@$(TASK) build

dev-api:
	@$(TASK) dev-api

dev-web:
	@$(TASK) dev-web

smoke:
	@$(TASK) smoke

eval-rag:
	@$(TASK) eval-rag

eval-metrics:
	@$(TASK) eval-metrics

eval-agent:
	@$(TASK) eval-agent

degrade-check:
	@$(TASK) degrade-check

docker-build:
	@$(TASK) docker-build

docker-up:
	@$(TASK) docker-up

docker-down:
	@$(TASK) docker-down

clean:
	@$(TASK) clean

tree:
	@$(TASK) tree
