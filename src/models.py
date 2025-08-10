from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any
from enum import Enum


class Role(Enum):
    """RBAC 權限角色定義"""
    ADMIN = "Admin"
    EDITOR = "Editor"
    VIEWER = "Viewer"


@dataclass
class ClusterInfo:
    """從 cluster-info.txt 解析的資料結構"""
    site: str
    product: str
    prodsuite: str
    
    @classmethod
    def from_line(cls, line: str) -> 'ClusterInfo':
        """從 cluster-info.txt 的一行建立 ClusterInfo"""
        parts = line.strip().split('|')
        if len(parts) != 3:
            raise ValueError(f"Invalid cluster-info format: {line}")
        return cls(site=parts[0], product=parts[1], prodsuite=parts[2])


@dataclass
class DepartmentInfo:
    """從 orgs_employees.yaml 解析的部門資料"""
    depdit: str
    members: List[str]
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'DepartmentInfo':
        """從字典建立 DepartmentInfo"""
        return cls(
            depdit=data['depdid'],
            members=data.get('members', [])
        )


@dataclass
class Product:
    """產品類別，對應 Grafana folder"""
    id: str
    name: str
    site: str
    prodsuite: str
    grafana_folder_id: Optional[str] = None
    grafana_folder_uid: Optional[str] = None
    permissions: Dict[str, Role] = field(default_factory=dict)
    
    def grant_permission(self, user_email: str, role: Role) -> None:
        """授予用戶對產品的權限"""
        self.permissions[user_email] = role
    
    def get_permission(self, user_email: str) -> Optional[Role]:
        """獲取用戶對產品的權限"""
        return self.permissions.get(user_email)


@dataclass
class Team:
    """團隊類別，對應 Grafana team"""
    id: str
    name: str
    depdit: str
    prodsuite: str
    members: List[str] = field(default_factory=list)
    grafana_team_id: Optional[int] = None
    default_role: Role = Role.VIEWER
    
    def add_members(self, member_emails: List[str]) -> None:
        """批量添加團隊成員"""
        for email in member_emails:
            if email not in self.members:
                self.members.append(email)
    
    def remove_member(self, member_email: str) -> None:
        """移除團隊成員"""
        if member_email in self.members:
            self.members.remove(member_email)
    
    def is_member(self, user_email: str) -> bool:
        """檢查是否為團隊成員"""
        return user_email in self.members


@dataclass
class ProdSuite:
    """產品套件類別，對應 Grafana org"""
    id: str
    name: str
    teams: List[Team] = field(default_factory=list)
    products: List[Product] = field(default_factory=list)
    grafana_org_id: Optional[int] = None
    
    def add_team(self, team: Team) -> None:
        """添加團隊到產品套件"""
        if team not in self.teams:
            self.teams.append(team)
    
    def add_product(self, product: Product) -> None:
        """添加產品到產品套件"""
        if product not in self.products:
            self.products.append(product)
    
    def get_team_by_depdit(self, depdit: str) -> Optional[Team]:
        """根據部門名稱獲取團隊"""
        for team in self.teams:
            if team.depdit == depdit:
                return team
        return None
    
    def get_products_by_site(self, site: str) -> List[Product]:
        """根據站點獲取產品"""
        return [p for p in self.products if p.site == site]
    
    def get_all_members(self) -> List[str]:
        """獲取所有團隊成員"""
        members = set()
        for team in self.teams:
            members.update(team.members)
        return list(members)




@dataclass
class RBACConfig:
    """RBAC 配置類別"""
    prod_suites: Dict[str, ProdSuite] = field(default_factory=dict)
    cluster_infos: List[ClusterInfo] = field(default_factory=list)
    department_infos: List[DepartmentInfo] = field(default_factory=list)
    
    def add_prod_suite(self, prod_suite: ProdSuite) -> None:
        """添加產品套件"""
        self.prod_suites[prod_suite.id] = prod_suite
    
    def get_prod_suite(self, suite_id: str) -> Optional[ProdSuite]:
        """根據 ID 獲取產品套件"""
        return self.prod_suites.get(suite_id)
    
    
    def get_user_permissions(self, user_email: str) -> Dict[str, Any]:
        """獲取用戶的所有權限"""
        permissions = {
            "prodsuites": {},
            "teams": {},
            "products": {}
        }
        
        for suite in self.prod_suites.values():
            for team in suite.teams:
                if team.is_member(user_email):
                    permissions["teams"][team.id] = team.default_role
                    permissions["prodsuites"][suite.id] = team.default_role
                    
                    # 檢查產品權限
                    for product in suite.products:
                        product_role = product.get_permission(user_email)
                        if product_role:
                            permissions["products"][product.id] = product_role
                        else:
                            # 使用團隊預設權限
                            permissions["products"][product.id] = team.default_role
        
        return permissions
    
    def build_from_data_sources(self) -> None:
        """從資料來源建立完整的 RBAC 結構"""
        # 從 cluster_infos 建立產品和產品套件
        prodsuite_dict = {}
        for cluster_info in self.cluster_infos:
            if cluster_info.prodsuite not in prodsuite_dict:
                prodsuite_dict[cluster_info.prodsuite] = ProdSuite(
                    id=cluster_info.prodsuite,
                    name=cluster_info.prodsuite
                )
            
            product = Product(
                id=f"{cluster_info.site}-{cluster_info.product}",
                name=cluster_info.product,
                site=cluster_info.site,
                prodsuite=cluster_info.prodsuite
            )
            prodsuite_dict[cluster_info.prodsuite].add_product(product)
        
        # 從 department_infos 建立基本團隊（使用簡單映射）
        for dept_info in self.department_infos:
            # 為每個部門建立一個基本團隊
            team = Team(
                id=f"{dept_info.depdit}-team",
                name=f"{dept_info.depdit}-team",
                depdit=dept_info.depdit,
                prodsuite="",  # 將通過配置檔案決定
                default_role=Role.VIEWER  # 預設角色
            )
            team.add_members(dept_info.members)
            
            # 基於部門名稱的簡單邏輯分配到產品套件
            # 這將被實際的配置檔案邏輯替代
            for suite_name, suite in prodsuite_dict.items():
                suite.add_team(team)
        
        # 更新產品套件字典
        for suite in prodsuite_dict.values():
            self.add_prod_suite(suite)