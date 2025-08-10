import requests
import time
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
import logging

from .models import ProdSuite, Team, Product, Role


@dataclass
class GrafanaConfig:
    """Grafana 配置類別"""
    url: str
    api_key: str
    timeout: int = 30
    retries: int = 3
    retry_delay: int = 1
    verify_ssl: bool = True


class GrafanaAPIError(Exception):
    """Grafana API 錯誤"""
    def __init__(self, message: str, status_code: Optional[int] = None):
        super().__init__(message)
        self.status_code = status_code


class GrafanaClient:
    """Grafana API 客戶端"""
    
    def __init__(self, config: GrafanaConfig):
        self.config = config
        self.base_url = config.url.rstrip('/')
        self.session = requests.Session()
        self.session.headers.update({
            'Authorization': f'Bearer {config.api_key}',
            'Content-Type': 'application/json'
        })
        self.session.verify = config.verify_ssl
        
        self.logger = logging.getLogger(__name__)
    
    def _make_request(self, method: str, endpoint: str, **kwargs) -> requests.Response:
        """發送 API 請求，包含重試機制"""
        url = f"{self.base_url}/api/{endpoint.lstrip('/')}"
        
        for attempt in range(self.config.retries):
            try:
                response = self.session.request(
                    method, url, timeout=self.config.timeout, **kwargs
                )
                response.raise_for_status()
                return response
                
            except requests.exceptions.RequestException as e:
                self.logger.warning(f"API request failed (attempt {attempt + 1}): {e}")
                if attempt == self.config.retries - 1:
                    raise GrafanaAPIError(f"API request failed after {self.config.retries} attempts: {e}")
                time.sleep(self.config.retry_delay)
        
        raise GrafanaAPIError("Unexpected error in request retry logic")
    
    def test_connection(self) -> Dict[str, Any]:
        """測試 Grafana 連接"""
        try:
            response = self._make_request('GET', '/health')
            health_data = response.json()
            
            # 獲取版本資訊
            version_response = self._make_request('GET', '/frontend/settings')
            version_data = version_response.json()
            
            return {
                'status': 'connected',
                'health': health_data,
                'version': version_data.get('buildInfo', {}).get('version', 'unknown')
            }
        except Exception as e:
            return {
                'status': 'failed',
                'error': str(e)
            }
    
    # 組織管理
    def create_organization(self, name: str) -> Dict[str, Any]:
        """建立組織"""
        data = {'name': name}
        response = self._make_request('POST', '/orgs', json=data)
        return response.json()
    
    def get_organization_by_name(self, name: str) -> Optional[Dict[str, Any]]:
        """根據名稱獲取組織"""
        response = self._make_request('GET', '/orgs/name/' + name)
        if response.status_code == 404:
            return None
        return response.json()
    
    def get_organizations(self) -> List[Dict[str, Any]]:
        """獲取所有組織"""
        response = self._make_request('GET', '/orgs')
        return response.json()
    
    def switch_organization(self, org_id: int) -> None:
        """切換到指定組織"""
        data = {'orgId': org_id}
        self._make_request('POST', '/user/using/' + str(org_id), json=data)
    
    # 團隊管理
    def create_team(self, name: str, email: str = "", org_id: Optional[int] = None) -> Dict[str, Any]:
        """建立團隊"""
        if org_id:
            self.switch_organization(org_id)
        
        data = {
            'name': name,
            'email': email
        }
        response = self._make_request('POST', '/teams', json=data)
        return response.json()
    
    def get_team_by_name(self, name: str, org_id: Optional[int] = None) -> Optional[Dict[str, Any]]:
        """根據名稱獲取團隊"""
        if org_id:
            self.switch_organization(org_id)
        
        teams = self.get_teams()
        for team in teams:
            if team['name'] == name:
                return team
        return None
    
    def get_teams(self, org_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """獲取所有團隊"""
        if org_id:
            self.switch_organization(org_id)
        
        response = self._make_request('GET', '/teams/search')
        return response.json().get('teams', [])
    
    def add_team_member(self, team_id: int, user_id: int, org_id: Optional[int] = None) -> Dict[str, Any]:
        """添加團隊成員"""
        if org_id:
            self.switch_organization(org_id)
        
        data = {'userId': user_id}
        response = self._make_request('POST', f'/teams/{team_id}/members', json=data)
        return response.json()
    
    def remove_team_member(self, team_id: int, user_id: int, org_id: Optional[int] = None) -> None:
        """移除團隊成員"""
        if org_id:
            self.switch_organization(org_id)
        
        self._make_request('DELETE', f'/teams/{team_id}/members/{user_id}')
    
    def get_team_members(self, team_id: int, org_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """獲取團隊成員"""
        if org_id:
            self.switch_organization(org_id)
        
        response = self._make_request('GET', f'/teams/{team_id}/members')
        return response.json()
    
    # 用戶管理
    def create_user(self, name: str, email: str, login: str, password: str) -> Dict[str, Any]:
        """建立用戶"""
        data = {
            'name': name,
            'email': email,
            'login': login,
            'password': password
        }
        response = self._make_request('POST', '/admin/users', json=data)
        return response.json()
    
    def get_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        """根據 email 獲取用戶"""
        try:
            response = self._make_request('GET', f'/users/lookup?loginOrEmail={email}')
            return response.json()
        except GrafanaAPIError:
            return None
    
    def add_user_to_organization(self, user_id: int, org_id: int, role: str = "Viewer") -> Dict[str, Any]:
        """將用戶添加到組織"""
        data = {
            'loginOrEmail': '',  # 使用 user_id 時可為空
            'role': role
        }
        response = self._make_request('POST', f'/orgs/{org_id}/users', json=data)
        return response.json()
    
    # 資料夾管理
    def create_folder(self, title: str, uid: Optional[str] = None, org_id: Optional[int] = None) -> Dict[str, Any]:
        """建立資料夾"""
        if org_id:
            self.switch_organization(org_id)
        
        data = {'title': title}
        if uid:
            data['uid'] = uid
        
        response = self._make_request('POST', '/folders', json=data)
        return response.json()
    
    def get_folder_by_uid(self, uid: str, org_id: Optional[int] = None) -> Optional[Dict[str, Any]]:
        """根據 UID 獲取資料夾"""
        if org_id:
            self.switch_organization(org_id)
        
        try:
            response = self._make_request('GET', f'/folders/{uid}')
            return response.json()
        except GrafanaAPIError:
            return None
    
    def get_folders(self, org_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """獲取所有資料夾"""
        if org_id:
            self.switch_organization(org_id)
        
        response = self._make_request('GET', '/folders')
        return response.json()
    
    def update_folder_permissions(self, uid: str, permissions: List[Dict[str, Any]], 
                                org_id: Optional[int] = None) -> Dict[str, Any]:
        """更新資料夾權限"""
        if org_id:
            self.switch_organization(org_id)
        
        data = {'items': permissions}
        response = self._make_request('POST', f'/folders/{uid}/permissions', json=data)
        return response.json()
    
    def get_folder_permissions(self, uid: str, org_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """獲取資料夾權限"""
        if org_id:
            self.switch_organization(org_id)
        
        response = self._make_request('GET', f'/folders/{uid}/permissions')
        return response.json()
    
    # 儀表板管理
    def get_dashboards(self, folder_id: Optional[int] = None, org_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """獲取儀表板列表"""
        if org_id:
            self.switch_organization(org_id)
        
        params = {}
        if folder_id:
            params['folderId'] = folder_id
        
        response = self._make_request('GET', '/search', params=params)
        return response.json()
    
    def get_dashboard_by_uid(self, uid: str, org_id: Optional[int] = None) -> Optional[Dict[str, Any]]:
        """根據 UID 獲取儀表板"""
        if org_id:
            self.switch_organization(org_id)
        
        try:
            response = self._make_request('GET', f'/dashboards/uid/{uid}')
            return response.json()
        except GrafanaAPIError:
            return None
    
    def create_dashboard(self, dashboard_data: Dict[str, Any], folder_id: Optional[int] = None, 
                        org_id: Optional[int] = None) -> Dict[str, Any]:
        """建立儀表板"""
        if org_id:
            self.switch_organization(org_id)
        
        data = {
            'dashboard': dashboard_data,
            'overwrite': True
        }
        
        if folder_id:
            data['folderId'] = folder_id
        
        response = self._make_request('POST', '/dashboards/db', json=data)
        return response.json()
    
    def update_dashboard(self, dashboard_data: Dict[str, Any], org_id: Optional[int] = None) -> Dict[str, Any]:
        """更新儀表板"""
        if org_id:
            self.switch_organization(org_id)
        
        data = {
            'dashboard': dashboard_data,
            'overwrite': True
        }
        
        response = self._make_request('POST', '/dashboards/db', json=data)
        return response.json()
    
    def delete_dashboard(self, uid: str, org_id: Optional[int] = None) -> None:
        """刪除儀表板"""
        if org_id:
            self.switch_organization(org_id)
        
        self._make_request('DELETE', f'/dashboards/uid/{uid}')
    
    def copy_dashboards_between_orgs(self, source_org_id: int, target_org_id: int, 
                                   folder_mapping: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        """在組織間複製儀表板"""
        result = {
            'success': False,
            'dashboards_copied': 0,
            'errors': [],
            'details': []
        }
        
        try:
            # 獲取源組織的儀表板
            source_dashboards = self.get_dashboards(org_id=source_org_id)
            
            for dashboard_info in source_dashboards:
                if dashboard_info['type'] != 'dash-db':
                    continue  # 跳過非儀表板項目
                
                try:
                    # 獲取完整的儀表板資料
                    full_dashboard = self.get_dashboard_by_uid(dashboard_info['uid'], source_org_id)
                    if not full_dashboard:
                        result['errors'].append(f"Cannot find dashboard {dashboard_info['uid']}")
                        continue
                    
                    dashboard_data = full_dashboard['dashboard']
                    
                    # 處理資料夾映射
                    target_folder_id = None
                    source_folder_uid = dashboard_info.get('folderUid')
                    
                    if source_folder_uid and folder_mapping:
                        target_folder_uid = folder_mapping.get(source_folder_uid)
                        if target_folder_uid:
                            target_folder = self.get_folder_by_uid(target_folder_uid, target_org_id)
                            if target_folder:
                                target_folder_id = target_folder['id']
                    
                    # 重置一些欄位以避免衝突
                    dashboard_data['id'] = None
                    dashboard_data['version'] = 0
                    if 'meta' in full_dashboard:
                        del full_dashboard['meta']
                    
                    # 在目標組織建立儀表板
                    create_result = self.create_dashboard(
                        dashboard_data, target_folder_id, target_org_id
                    )
                    
                    result['dashboards_copied'] += 1
                    result['details'].append({
                        'title': dashboard_data['title'],
                        'uid': dashboard_info['uid'],
                        'new_uid': create_result.get('uid'),
                        'folder_id': target_folder_id
                    })
                    
                    self.logger.info(f"Copied dashboard: {dashboard_data['title']}")
                
                except Exception as e:
                    error_msg = f"Failed to copy dashboard {dashboard_info.get('title', 'Unknown')}: {e}"
                    result['errors'].append(error_msg)
                    self.logger.error(error_msg)
            
            result['success'] = len(result['errors']) == 0
            return result
        
        except Exception as e:
            result['errors'].append(f"Failed to copy dashboards: {e}")
            self.logger.error(f"Failed to copy dashboards between orgs: {e}")
            return result


class GrafanaSync:
    """Grafana 同步器"""
    
    def __init__(self, client: GrafanaClient):
        self.client = client
        self.logger = logging.getLogger(__name__)
    
    def sync_prod_suite(self, prod_suite: ProdSuite) -> Dict[str, Any]:
        """同步產品套件到 Grafana 組織"""
        result = {
            'prod_suite': prod_suite.name,
            'success': False,
            'org_id': None,
            'teams_synced': [],
            'folders_synced': [],
            'errors': []
        }
        
        try:
            # 1. 建立或獲取組織
            org = self.client.get_organization_by_name(prod_suite.name)
            if not org:
                org = self.client.create_organization(prod_suite.name)
                self.logger.info(f"Created organization: {prod_suite.name}")
            
            org_id = org['id']
            prod_suite.grafana_org_id = org_id
            result['org_id'] = org_id
            
            # 2. 同步團隊
            for team in prod_suite.teams:
                try:
                    team_result = self._sync_team(team, org_id)
                    result['teams_synced'].append(team_result)
                except Exception as e:
                    error_msg = f"Failed to sync team {team.name}: {e}"
                    result['errors'].append(error_msg)
                    self.logger.error(error_msg)
            
            # 3. 同步資料夾（產品）
            for product in prod_suite.products:
                try:
                    folder_result = self._sync_product_folder(product, org_id)
                    result['folders_synced'].append(folder_result)
                except Exception as e:
                    error_msg = f"Failed to sync product {product.name}: {e}"
                    result['errors'].append(error_msg)
                    self.logger.error(error_msg)
            
            # 4. 設定資料夾權限
            self._sync_folder_permissions(prod_suite, org_id)
            
            result['success'] = len(result['errors']) == 0
            return result
            
        except Exception as e:
            result['errors'].append(f"Failed to sync prod_suite: {e}")
            self.logger.error(f"Failed to sync prod_suite {prod_suite.name}: {e}")
            return result
    
    def _sync_team(self, team: Team, org_id: int) -> Dict[str, Any]:
        """同步團隊"""
        # 建立或獲取團隊
        grafana_team = self.client.get_team_by_name(team.name, org_id)
        if not grafana_team:
            grafana_team = self.client.create_team(team.name, org_id=org_id)
            self.logger.info(f"Created team: {team.name}")
        
        team.grafana_team_id = grafana_team['id']
        
        # 同步團隊成員
        current_members = self.client.get_team_members(grafana_team['id'], org_id)
        current_emails = {member.get('email', '') for member in current_members}
        
        members_added = 0
        for member_email in team.members:
            if member_email not in current_emails:
                # 獲取或建立用戶
                user = self.client.get_user_by_email(member_email)
                if user:
                    self.client.add_team_member(grafana_team['id'], user['id'], org_id)
                    members_added += 1
        
        return {
            'team_name': team.name,
            'team_id': grafana_team['id'],
            'members_added': members_added,
            'total_members': len(team.members)
        }
    
    def _sync_product_folder(self, product: Product, org_id: int) -> Dict[str, Any]:
        """同步產品資料夾"""
        folder_uid = f"prod-{product.id}"
        folder = self.client.get_folder_by_uid(folder_uid, org_id)
        
        if not folder:
            folder = self.client.create_folder(product.name, folder_uid, org_id)
            self.logger.info(f"Created folder: {product.name}")
        
        product.grafana_folder_id = folder['id']
        product.grafana_folder_uid = folder['uid']
        
        return {
            'product_name': product.name,
            'folder_id': folder['id'],
            'folder_uid': folder['uid']
        }
    
    def _sync_folder_permissions(self, prod_suite: ProdSuite, org_id: int) -> None:
        """同步資料夾權限"""
        for product in prod_suite.products:
            if not product.grafana_folder_uid:
                continue
            
            # 建立權限列表
            permissions = []
            
            # 為每個團隊設定權限
            for team in prod_suite.teams:
                if team.grafana_team_id:
                    permission_level = self._role_to_permission_level(team.default_role)
                    permissions.append({
                        'teamId': team.grafana_team_id,
                        'permission': permission_level
                    })
            
            if permissions:
                self.client.update_folder_permissions(
                    product.grafana_folder_uid, permissions, org_id
                )
    
    def _role_to_permission_level(self, role: Role) -> int:
        """將角色轉換為 Grafana 權限級別"""
        role_mapping = {
            Role.ADMIN: 4,      # Admin
            Role.EDITOR: 2,     # Edit
            Role.VIEWER: 1      # View
        }
        return role_mapping.get(role, 1)
    
    def get_sync_status(self, prod_suite: ProdSuite) -> Dict[str, Any]:
        """獲取同步狀態"""
        status = {
            'prod_suite': prod_suite.name,
            'org_exists': False,
            'org_id': prod_suite.grafana_org_id,
            'teams_status': [],
            'folders_status': []
        }
        
        if prod_suite.grafana_org_id:
            # 檢查組織是否存在
            try:
                org = self.client.get_organization_by_name(prod_suite.name)
                status['org_exists'] = org is not None
            except:
                status['org_exists'] = False
            
            # 檢查團隊狀態
            for team in prod_suite.teams:
                team_status = {
                    'name': team.name,
                    'exists': False,
                    'member_count': 0
                }
                
                if team.grafana_team_id:
                    try:
                        members = self.client.get_team_members(
                            team.grafana_team_id, prod_suite.grafana_org_id
                        )
                        team_status['exists'] = True
                        team_status['member_count'] = len(members)
                    except:
                        pass
                
                status['teams_status'].append(team_status)
            
            # 檢查資料夾狀態
            for product in prod_suite.products:
                folder_status = {
                    'name': product.name,
                    'exists': False,
                    'uid': product.grafana_folder_uid
                }
                
                if product.grafana_folder_uid:
                    try:
                        folder = self.client.get_folder_by_uid(
                            product.grafana_folder_uid, prod_suite.grafana_org_id
                        )
                        folder_status['exists'] = folder is not None
                    except:
                        pass
                
                status['folders_status'].append(folder_status)
        
        return status
    
    def sync_dashboards_from_main_org(self, main_org_name: str = "Main") -> Dict[str, Any]:
        """從主組織同步儀表板到其他所有組織"""
        result = {
            'success': False,
            'main_org_id': None,
            'target_orgs_synced': 0,
            'total_dashboards_copied': 0,
            'sync_details': {},
            'errors': []
        }
        
        try:
            # 獲取主組織
            main_org = self.client.get_organization_by_name(main_org_name)
            if not main_org:
                result['errors'].append(f"Main organization '{main_org_name}' not found")
                return result
            
            main_org_id = main_org['id']
            result['main_org_id'] = main_org_id
            
            # 獲取所有組織
            all_orgs = self.client.get_organizations()
            target_orgs = [org for org in all_orgs if org['name'] != main_org_name]
            
            if not target_orgs:
                result['errors'].append("No target organizations found")
                return result
            
            # 建立資料夾映射（主組織資料夾 UID -> 目標組織資料夾 UID）
            main_folders = self.client.get_folders(main_org_id)
            main_folder_map = {folder['uid']: folder for folder in main_folders}
            
            # 對每個目標組織同步儀表板
            for target_org in target_orgs:
                target_org_id = target_org['id']
                target_org_name = target_org['name']
                
                try:
                    # 獲取目標組織的資料夾
                    target_folders = self.client.get_folders(target_org_id)
                    target_folder_map = {folder['title']: folder['uid'] for folder in target_folders}
                    
                    # 建立資料夾映射（根據 title 匹配）
                    folder_mapping = {}
                    for main_uid, main_folder in main_folder_map.items():
                        main_title = main_folder['title']
                        if main_title in target_folder_map:
                            folder_mapping[main_uid] = target_folder_map[main_title]
                    
                    # 複製儀表板
                    copy_result = self.client.copy_dashboards_between_orgs(
                        main_org_id, target_org_id, folder_mapping
                    )
                    
                    result['sync_details'][target_org_name] = copy_result
                    result['total_dashboards_copied'] += copy_result['dashboards_copied']
                    
                    if copy_result['success']:
                        result['target_orgs_synced'] += 1
                        self.logger.info(f"Successfully synced dashboards to org: {target_org_name}")
                    else:
                        result['errors'].extend([
                            f"Org {target_org_name}: {error}" for error in copy_result['errors']
                        ])
                
                except Exception as e:
                    error_msg = f"Failed to sync dashboards to org {target_org_name}: {e}"
                    result['errors'].append(error_msg)
                    self.logger.error(error_msg)
            
            result['success'] = len(result['errors']) == 0
            return result
        
        except Exception as e:
            result['errors'].append(f"Dashboard sync operation failed: {e}")
            self.logger.error(f"Dashboard sync failed: {e}")
            return result
    
    def get_dashboard_sync_status(self, main_org_name: str = "Main") -> Dict[str, Any]:
        """獲取儀表板同步狀態"""
        try:
            # 獲取主組織
            main_org = self.client.get_organization_by_name(main_org_name)
            if not main_org:
                return {'error': f"Main organization '{main_org_name}' not found"}
            
            main_org_id = main_org['id']
            
            # 獲取主組織的儀表板
            main_dashboards = self.client.get_dashboards(org_id=main_org_id)
            main_dashboard_map = {db['uid']: db for db in main_dashboards if db['type'] == 'dash-db'}
            
            # 獲取所有其他組織
            all_orgs = self.client.get_organizations()
            target_orgs = [org for org in all_orgs if org['name'] != main_org_name]
            
            status = {
                'main_org': {
                    'name': main_org_name,
                    'id': main_org_id,
                    'dashboard_count': len(main_dashboard_map)
                },
                'target_orgs': {}
            }
            
            for target_org in target_orgs:
                target_org_id = target_org['id']
                target_org_name = target_org['name']
                
                try:
                    target_dashboards = self.client.get_dashboards(org_id=target_org_id)
                    target_dashboard_map = {db['uid']: db for db in target_dashboards if db['type'] == 'dash-db'}
                    
                    # 計算同步狀態
                    matched_dashboards = 0
                    missing_dashboards = []
                    
                    for main_uid, main_db in main_dashboard_map.items():
                        if main_uid in target_dashboard_map:
                            matched_dashboards += 1
                        else:
                            missing_dashboards.append({
                                'uid': main_uid,
                                'title': main_db['title']
                            })
                    
                    status['target_orgs'][target_org_name] = {
                        'id': target_org_id,
                        'dashboard_count': len(target_dashboard_map),
                        'matched_dashboards': matched_dashboards,
                        'missing_dashboards': missing_dashboards,
                        'sync_percentage': (matched_dashboards / len(main_dashboard_map)) * 100 if main_dashboard_map else 100
                    }
                
                except Exception as e:
                    status['target_orgs'][target_org_name] = {
                        'id': target_org_id,
                        'error': str(e)
                    }
            
            return status
        
        except Exception as e:
            return {'error': str(e)}