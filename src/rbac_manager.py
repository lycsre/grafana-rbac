import logging
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass

from .models import RBACConfig, ProdSuite, Team, Product, Role
from .config_loader import RBACConfigBuilder, EnvironmentManager
from .grafana_client import GrafanaClient, GrafanaSync, GrafanaConfig


@dataclass
class SyncResult:
    """同步結果"""
    success: bool
    environment: str
    prod_suites_synced: int
    teams_synced: int
    folders_synced: int
    errors: List[str]
    warnings: List[str]


@dataclass
class ValidationResult:
    """驗證結果"""
    valid: bool
    errors: List[str]
    warnings: List[str]


class RBACManager:
    """RBAC 管理器 - 核心業務邏輯"""
    
    def __init__(self, config_root: str = "config"):
        self.env_manager = EnvironmentManager(config_root)
        self.logger = logging.getLogger(__name__)
    
    def validate_data_sources(self, cluster_info_path: str, 
                             orgs_employees_path: str) -> ValidationResult:
        """驗證資料來源"""
        result = ValidationResult(valid=True, errors=[], warnings=[])
        
        try:
            # 驗證檔案格式和內容
            validation_errors = self.env_manager.rbac_builder.validate_data_sources(
                cluster_info_path, orgs_employees_path
            )
            
            result.errors.extend(validation_errors)
            result.valid = len(result.errors) == 0
            
            if result.valid:
                self.logger.info("Data source validation passed")
            else:
                self.logger.error(f"Data source validation failed: {result.errors}")
        
        except Exception as e:
            result.errors.append(f"Validation error: {e}")
            result.valid = False
            self.logger.error(f"Data source validation error: {e}")
        
        return result
    
    def validate_environment_config(self, environment: str) -> ValidationResult:
        """驗證環境配置"""
        result = ValidationResult(valid=True, errors=[], warnings=[])
        
        try:
            env_status = self.env_manager.get_environment_status(environment)
            
            if not env_status['exists']:
                result.errors.append(f"Environment '{environment}' does not exist")
            
            result.errors.extend(env_status['errors'])
            result.valid = len(result.errors) == 0
            
            if result.valid:
                self.logger.info(f"Environment {environment} validation passed")
            else:
                self.logger.error(f"Environment {environment} validation failed: {result.errors}")
        
        except Exception as e:
            result.errors.append(f"Environment validation error: {e}")
            result.valid = False
            self.logger.error(f"Environment validation error: {e}")
        
        return result
    
    def build_rbac_config(self, environment: str, cluster_info_path: str,
                         orgs_employees_path: str) -> RBACConfig:
        """建立 RBAC 配置"""
        try:
            rbac_config = self.env_manager.rbac_builder.build_rbac_config(
                environment, cluster_info_path, orgs_employees_path
            )
            
            self.logger.info(f"Built RBAC config for environment: {environment}")
            self.logger.info(f"Found {len(rbac_config.prod_suites)} prod suites")
            
            return rbac_config
        
        except Exception as e:
            self.logger.error(f"Failed to build RBAC config: {e}")
            raise
    
    def create_grafana_client(self, environment: str) -> GrafanaClient:
        """建立 Grafana 客戶端"""
        try:
            env_config = self.env_manager.config_loader.load_environment_config(environment)
            grafana_config_data = env_config.get('grafana', {})
            
            if not grafana_config_data:
                raise ValueError(f"No Grafana configuration found for environment: {environment}")
            
            grafana_config = GrafanaConfig(
                url=grafana_config_data.get('url', ''),
                api_key=grafana_config_data.get('api_key', ''),
                timeout=grafana_config_data.get('timeout', 30),
                retries=grafana_config_data.get('api', {}).get('retries', 3),
                retry_delay=grafana_config_data.get('api', {}).get('retry_delay', 1),
                verify_ssl=grafana_config_data.get('api', {}).get('verify_ssl', True)
            )
            
            if not grafana_config.url or not grafana_config.api_key:
                raise ValueError("Grafana URL and API key are required")
            
            client = GrafanaClient(grafana_config)
            self.logger.info(f"Created Grafana client for environment: {environment}")
            
            return client
        
        except Exception as e:
            self.logger.error(f"Failed to create Grafana client: {e}")
            raise
    
    def test_grafana_connection(self, environment: str) -> Dict[str, Any]:
        """測試 Grafana 連接"""
        try:
            client = self.create_grafana_client(environment)
            connection_result = client.test_connection()
            
            self.logger.info(f"Grafana connection test for {environment}: {connection_result['status']}")
            return connection_result
        
        except Exception as e:
            self.logger.error(f"Grafana connection test failed: {e}")
            return {
                'status': 'failed',
                'error': str(e)
            }
    
    def sync_to_grafana(self, environment: str, cluster_info_path: str,
                       orgs_employees_path: str, dry_run: bool = False) -> SyncResult:
        """同步 RBAC 設定到 Grafana"""
        result = SyncResult(
            success=False,
            environment=environment,
            prod_suites_synced=0,
            teams_synced=0,
            folders_synced=0,
            errors=[],
            warnings=[]
        )
        
        try:
            # 1. 驗證環境和資料來源
            env_validation = self.validate_environment_config(environment)
            if not env_validation.valid:
                result.errors.extend(env_validation.errors)
                return result
            
            data_validation = self.validate_data_sources(cluster_info_path, orgs_employees_path)
            if not data_validation.valid:
                result.errors.extend(data_validation.errors)
                return result
            
            # 2. 建立 RBAC 配置
            rbac_config = self.build_rbac_config(environment, cluster_info_path, orgs_employees_path)
            
            if dry_run:
                # Dry run 模式：只顯示將要執行的操作
                result = self._perform_dry_run(result, rbac_config)
                result.success = True
                return result
            
            # 3. 建立 Grafana 客戶端和同步器
            client = self.create_grafana_client(environment)
            sync_engine = GrafanaSync(client)
            
            # 4. 測試連接
            connection_test = client.test_connection()
            if connection_test['status'] != 'connected':
                result.errors.append(f"Grafana connection failed: {connection_test.get('error', 'Unknown error')}")
                return result
            
            # 5. 同步每個產品套件
            for suite_id, prod_suite in rbac_config.prod_suites.items():
                try:
                    sync_result = sync_engine.sync_prod_suite(prod_suite)
                    
                    if sync_result['success']:
                        result.prod_suites_synced += 1
                        result.teams_synced += len(sync_result['teams_synced'])
                        result.folders_synced += len(sync_result['folders_synced'])
                        
                        self.logger.info(f"Successfully synced prod suite: {prod_suite.name}")
                    else:
                        result.errors.extend(sync_result['errors'])
                        self.logger.error(f"Failed to sync prod suite {prod_suite.name}: {sync_result['errors']}")
                
                except Exception as e:
                    error_msg = f"Error syncing prod suite {prod_suite.name}: {e}"
                    result.errors.append(error_msg)
                    self.logger.error(error_msg)
            
            result.success = len(result.errors) == 0
            
            if result.success:
                self.logger.info(f"Sync completed successfully for environment: {environment}")
            else:
                self.logger.error(f"Sync completed with errors for environment: {environment}")
        
        except Exception as e:
            error_msg = f"Sync operation failed: {e}"
            result.errors.append(error_msg)
            self.logger.error(error_msg)
        
        return result
    
    def _perform_dry_run(self, result: SyncResult, rbac_config: RBACConfig) -> SyncResult:
        """執行 dry run，預覽將要執行的操作"""
        self.logger.info("Performing dry run - no changes will be made")
        
        for suite_id, prod_suite in rbac_config.prod_suites.items():
            result.prod_suites_synced += 1
            result.teams_synced += len(prod_suite.teams)
            result.folders_synced += len(prod_suite.products)
            
            self.logger.info(f"[DRY RUN] Would sync prod suite: {prod_suite.name}")
            self.logger.info(f"[DRY RUN]   - Teams: {[team.name for team in prod_suite.teams]}")
            self.logger.info(f"[DRY RUN]   - Products: {[product.name for product in prod_suite.products]}")
        
        return result
    
    def get_sync_status(self, environment: str, cluster_info_path: str,
                       orgs_employees_path: str) -> Dict[str, Any]:
        """獲取同步狀態"""
        try:
            # 建立 RBAC 配置
            rbac_config = self.build_rbac_config(environment, cluster_info_path, orgs_employees_path)
            
            # 建立 Grafana 客戶端
            client = self.create_grafana_client(environment)
            sync_engine = GrafanaSync(client)
            
            # 檢查每個產品套件的同步狀態
            status = {
                'environment': environment,
                'connection_status': client.test_connection(),
                'prod_suites': {}
            }
            
            for suite_id, prod_suite in rbac_config.prod_suites.items():
                suite_status = sync_engine.get_sync_status(prod_suite)
                status['prod_suites'][suite_id] = suite_status
            
            return status
        
        except Exception as e:
            return {
                'environment': environment,
                'error': str(e)
            }
    
    def get_user_permissions(self, user_email: str, environment: str,
                           cluster_info_path: str, orgs_employees_path: str) -> Dict[str, Any]:
        """獲取用戶的所有權限"""
        try:
            rbac_config = self.build_rbac_config(environment, cluster_info_path, orgs_employees_path)
            permissions = rbac_config.get_user_permissions(user_email)
            
            return {
                'user_email': user_email,
                'environment': environment,
                'permissions': permissions
            }
        
        except Exception as e:
            return {
                'user_email': user_email,
                'environment': environment,
                'error': str(e)
            }
    
    def list_environments(self) -> List[Dict[str, Any]]:
        """列出所有環境"""
        return self.env_manager.list_all_environments()
    
    def show_mappings(self, environment: str) -> Dict[str, Any]:
        """顯示當前的映射配置"""
        try:
            env_config = self.env_manager.config_loader.load_environment_config(environment)
            rbac_mappings = env_config.get('rbac_mappings', {}).get('depdit_mappings', {})
            
            mappings_info = {
                'environment': environment,
                'mappings': {}
            }
            
            for depdit, config in rbac_mappings.items():
                mappings_info['mappings'][depdit] = {
                    'grafana_team': config.get('grafana_team', f"{depdit}-team"),
                    'prodsuite': config.get('prodsuite', ''),
                    'prodsuites': config.get('prodsuites', []),
                    'default_role': config.get('default_role', 'viewer')
                }
            
            return mappings_info
        
        except Exception as e:
            return {
                'environment': environment,
                'error': str(e)
            }
    
    def sync_dashboards_from_main_org(self, environment: str, main_org_name: str = "Main") -> Dict[str, Any]:
        """從主組織同步儀表板到其他組織"""
        try:
            client = self.create_grafana_client(environment)
            sync_engine = GrafanaSync(client)
            
            result = sync_engine.sync_dashboards_from_main_org(main_org_name)
            
            if result['success']:
                self.logger.info(f"Dashboard sync completed for environment: {environment}")
                self.logger.info(f"Synced {result['total_dashboards_copied']} dashboards to {result['target_orgs_synced']} organizations")
            else:
                self.logger.error(f"Dashboard sync failed for environment: {environment}")
                for error in result['errors']:
                    self.logger.error(f"  {error}")
            
            return result
        
        except Exception as e:
            self.logger.error(f"Dashboard sync operation failed: {e}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def get_dashboard_sync_status(self, environment: str, main_org_name: str = "Main") -> Dict[str, Any]:
        """獲取儀表板同步狀態"""
        try:
            client = self.create_grafana_client(environment)
            sync_engine = GrafanaSync(client)
            
            status = sync_engine.get_dashboard_sync_status(main_org_name)
            status['environment'] = environment
            
            return status
        
        except Exception as e:
            return {
                'environment': environment,
                'error': str(e)
            }


class DiffCalculator:
    """差異計算器"""
    
    def __init__(self, rbac_manager: RBACManager):
        self.rbac_manager = rbac_manager
        self.logger = logging.getLogger(__name__)
    
    def calculate_diff(self, environment: str, cluster_info_path: str,
                      orgs_employees_path: str) -> Dict[str, Any]:
        """計算本地配置與 Grafana 的差異"""
        try:
            # 獲取本地配置
            rbac_config = self.rbac_manager.build_rbac_config(
                environment, cluster_info_path, orgs_employees_path
            )
            
            # 獲取 Grafana 狀態
            sync_status = self.rbac_manager.get_sync_status(
                environment, cluster_info_path, orgs_employees_path
            )
            
            diff = {
                'environment': environment,
                'changes_needed': False,
                'prod_suites': {}
            }
            
            for suite_id, prod_suite in rbac_config.prod_suites.items():
                suite_diff = self._calculate_suite_diff(
                    prod_suite, sync_status['prod_suites'].get(suite_id, {})
                )
                
                if suite_diff['has_changes']:
                    diff['changes_needed'] = True
                
                diff['prod_suites'][suite_id] = suite_diff
            
            return diff
        
        except Exception as e:
            return {
                'environment': environment,
                'error': str(e)
            }
    
    def _calculate_suite_diff(self, local_suite: ProdSuite,
                            remote_status: Dict[str, Any]) -> Dict[str, Any]:
        """計算產品套件差異"""
        diff = {
            'name': local_suite.name,
            'has_changes': False,
            'org_needs_creation': not remote_status.get('org_exists', False),
            'teams': {},
            'folders': {}
        }
        
        if diff['org_needs_creation']:
            diff['has_changes'] = True
        
        # 檢查團隊差異
        remote_teams = {t['name']: t for t in remote_status.get('teams_status', [])}
        for team in local_suite.teams:
            remote_team = remote_teams.get(team.name, {})
            team_diff = {
                'needs_creation': not remote_team.get('exists', False),
                'member_count_local': len(team.members),
                'member_count_remote': remote_team.get('member_count', 0)
            }
            
            if team_diff['needs_creation'] or team_diff['member_count_local'] != team_diff['member_count_remote']:
                team_diff['has_changes'] = True
                diff['has_changes'] = True
            else:
                team_diff['has_changes'] = False
            
            diff['teams'][team.name] = team_diff
        
        # 檢查資料夾差異
        remote_folders = {f['name']: f for f in remote_status.get('folders_status', [])}
        for product in local_suite.products:
            remote_folder = remote_folders.get(product.name, {})
            folder_diff = {
                'needs_creation': not remote_folder.get('exists', False)
            }
            
            if folder_diff['needs_creation']:
                folder_diff['has_changes'] = True
                diff['has_changes'] = True
            else:
                folder_diff['has_changes'] = False
            
            diff['folders'][product.name] = folder_diff
        
        return diff