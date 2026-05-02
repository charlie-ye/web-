# src/config.py
"""配置加载模块"""
import os
import re
import yaml
from pathlib import Path
from typing import Any, Dict

class Config:
    _instance = None
    _config = {}

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if not self._config:
            self.load()

    def load(self, path: str = 'config.yaml') -> Dict[str, Any]:
        """加载配置文件，支持环境变量替换"""
        config_path = Path(path)
        if not config_path.exists():
            config_path = Path('config.example.yaml')

        with open(config_path, 'r', encoding='utf-8') as f:
            content = f.read()

        # 替换 ${VAR} 为环境变量
        def replace_env(match):
            var_name = match.group(1)
            return os.environ.get(var_name, '')

        content = re.sub(r'\$\{(\w+)\}', replace_env, content)
        self._config = yaml.safe_load(content)
        return self._config

    def get(self, *keys, default=None):
        """获取配置值"""
        value = self._config
        for key in keys:
            if isinstance(value, dict):
                value = value.get(key)
            else:
                return default
        return value if value is not None else default

    @property
    def database(self):
        return self.get('database', default={})

    @property
    def sources(self):
        return self.get('sources', default=[])

    @property
    def processing(self):
        return self.get('processing', default={})

    @property
    def output(self):
        return self.get('output', default={})

# 全局配置实例
config = Config()