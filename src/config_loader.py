import os
import yaml
from typing import Dict, Any, Optional, List
from pathlib import Path

from .models import RBACConfig
from .parsers import ClusterInfoParser, OrgsEmployeesParser, DataSourceValidator


class ConfigLoader:
    """多環境配置載入器"""
    
    def __init__(self, config_root: str = "config"):
        self.config_root = Path(config_root)
    
    def load_environment_config(self, environment: str) -> Dict[str, Any]:
        """載入指定環境的配置"""
        env_config_dir = self.config_root / environment
        
        if not env_config_dir.exists():
            raise ValueError(f"Environment configuration not found: {environment}")
        
        config = {}
        
        # 1. 載入環境特定配置
        config = self._load_env_specific_config(environment)
        
        # 2. 環境變數覆蓋
        config = self._apply_env_overrides(config, environment)
        
        return config
    
    
    def _load_env_specific_config(self, environment: str) -> Dict[str, Any]:
        """載入環境特定配置"""
        env_config_dir = self.config_root / environment
        config = {}
        
        # 載入所有 prodsuite 配置檔案
        prodsuite_configs = {}
        for yaml_file in env_config_dir.glob("prodsuite-*.yaml"):
            prodsuite_name = yaml_file.stem  # 移除 .yaml 擴展名
            with open(yaml_file, 'r', encoding='utf-8') as f:
                prodsuite_configs[prodsuite_name] = yaml.safe_load(f)
        
        if prodsuite_configs:
            config['prodsuites'] = prodsuite_configs
        
        
        return config
    
    
    def _apply_env_overrides(self, config: Dict[str, Any], environment: str) -> Dict[str, Any]:
        """應用環境變數覆蓋（簡化版）"""
        # 目前僅返回原配置，環境變數覆蓋邏輯可在需要時重新實現
        return config
    
    def list_available_environments(self) -> List[str]:
        """列出可用的環境"""
        environments = []
        
        if self.config_root.exists():
            for item in self.config_root.iterdir():
                if (item.is_dir() and 
                    item.name not in ["templates", "docker"] and
                    not item.name.startswith('.')):
                    environments.append(item.name)
        
        return sorted(environments)
    
    def validate_environment(self, environment: str) -> List[str]:
        """驗證環境配置，返回錯誤訊息列表"""
        errors = []
        
        try:
            config = self.load_environment_config(environment)
            
            # 檢查 prodsuite 配置
            if 'prodsuites' not in config:
                errors.append("Missing prodsuites configuration")
            else:
                prodsuites = config['prodsuites']
                if not prodsuites:
                    errors.append("No prodsuite configurations found")
            
            
        except Exception as e:
            errors.append(f"Error loading environment config: {e}")
        
        return errors


class RBACConfigBuilder:
    """RBAC 配置建構器"""
    
    def __init__(self, config_loader: ConfigLoader):
        self.config_loader = config_loader
    
    def build_rbac_config(self, environment: str,
                         cluster_info_path: str,
                         orgs_employees_path: str) -> RBACConfig:
        """建立完整的 RBAC 配置"""
        # 載入環境配置
        env_config = self.config_loader.load_environment_config(environment)
        
        # 解析資料來源
        cluster_infos = ClusterInfoParser.parse_file(cluster_info_path)
        department_infos = OrgsEmployeesParser.parse_file(orgs_employees_path)
        
        # 驗證資料一致性
        validation_errors = DataSourceValidator.validate_basic_data(
            cluster_infos, department_infos
        )
        
        if validation_errors:
            raise ValueError(f"Data validation failed: {'; '.join(validation_errors)}")
        
        # 建立 RBAC 配置
        rbac_config = RBACConfig(
            cluster_infos=cluster_infos,
            department_infos=department_infos
        )
        
        # 從資料來源建立完整結構
        rbac_config.build_from_data_sources()
        
        return rbac_config
    
    
    def validate_data_sources(self, cluster_info_path: str,
                            orgs_employees_path: str) -> List[str]:
        """驗證資料來源檔案"""
        errors = []
        
        try:
            cluster_infos = ClusterInfoParser.parse_file(cluster_info_path)
            cluster_errors = DataSourceValidator.validate_cluster_info(cluster_infos)
            errors.extend(cluster_errors)
        except Exception as e:
            errors.append(f"Cluster info file error: {e}")
        
        try:
            department_infos = OrgsEmployeesParser.parse_file(orgs_employees_path)
            dept_errors = DataSourceValidator.validate_department_info(department_infos)
            errors.extend(dept_errors)
        except Exception as e:
            errors.append(f"Orgs employees file error: {e}")
        
        return errors


class EnvironmentManager:
    """環境管理器"""
    
    def __init__(self, config_root: str = "config"):
        self.config_loader = ConfigLoader(config_root)
        self.rbac_builder = RBACConfigBuilder(self.config_loader)
    
    def get_environment_status(self, environment: str) -> Dict[str, Any]:
        """獲取環境狀態資訊"""
        status = {
            "environment": environment,
            "exists": False,
            "valid": False,
            "errors": [],
            "config_files": []
        }
        
        # 檢查環境是否存在
        available_envs = self.config_loader.list_available_environments()
        if environment in available_envs:
            status["exists"] = True
            
            # 驗證配置
            validation_errors = self.config_loader.validate_environment(environment)
            status["errors"] = validation_errors
            status["valid"] = len(validation_errors) == 0
            
            # 列出配置檔案
            env_dir = Path(self.config_loader.config_root) / environment
            if env_dir.exists():
                config_files = [f.name for f in env_dir.glob("*.yaml")]
                status["config_files"] = config_files
                status["prodsuite_count"] = len([f for f in config_files if f.startswith("prodsuite-")])
        else:
            status["errors"] = [f"Environment '{environment}' not found"]
        
        return status
    
    def list_all_environments(self) -> List[Dict[str, Any]]:
        """列出所有環境及其狀態"""
        environments = []
        available_envs = self.config_loader.list_available_environments()
        
        for env in available_envs:
            env_status = self.get_environment_status(env)
            environments.append(env_status)
        
        return environments