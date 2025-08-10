import yaml
from typing import List, Dict, Any
from pathlib import Path

from .models import ClusterInfo, DepartmentInfo, Role


class ClusterInfoParser:
    """解析 cluster-info.txt 檔案"""
    
    @staticmethod
    def parse_file(file_path: str) -> List[ClusterInfo]:
        """
        解析 cluster-info.txt 檔案
        格式: site|product|prodsuite
        """
        cluster_infos = []
        
        try:
            with open(file_path, 'r', encoding='utf-8') as file:
                for line_num, line in enumerate(file, 1):
                    line = line.strip()
                    if not line or line.startswith('#'):
                        continue
                    
                    try:
                        cluster_info = ClusterInfo.from_line(line)
                        cluster_infos.append(cluster_info)
                    except ValueError as e:
                        raise ValueError(f"Line {line_num}: {e}")
        
        except FileNotFoundError:
            raise FileNotFoundError(f"Cluster info file not found: {file_path}")
        except Exception as e:
            raise RuntimeError(f"Error parsing cluster info file: {e}")
        
        return cluster_infos
    
    @staticmethod
    def get_unique_prodsuites(cluster_infos: List[ClusterInfo]) -> List[str]:
        """獲取所有唯一的產品套件名稱"""
        return list(set(info.prodsuite for info in cluster_infos))
    
    @staticmethod
    def get_products_by_prodsuite(cluster_infos: List[ClusterInfo], prodsuite: str) -> List[ClusterInfo]:
        """獲取特定產品套件的所有產品"""
        return [info for info in cluster_infos if info.prodsuite == prodsuite]


class OrgsEmployeesParser:
    """解析 orgs_employees.yaml 檔案"""
    
    @staticmethod
    def parse_file(file_path: str) -> List[DepartmentInfo]:
        """
        解析 orgs_employees.yaml 檔案
        格式: {"org": [{"depdid": "department-A", "members": ["user@test.com", ...]}]}
        """
        department_infos = []
        
        try:
            with open(file_path, 'r', encoding='utf-8') as file:
                data = yaml.safe_load(file)
                
                if not isinstance(data, dict):
                    raise ValueError("Expected a dictionary with 'org' key")
                
                if 'org' not in data:
                    raise ValueError("Missing required field: org")
                
                org_data = data['org']
                if not isinstance(org_data, list):
                    raise ValueError("Expected 'org' to contain a list of department objects")
                
                for item in org_data:
                    if not isinstance(item, dict):
                        raise ValueError("Each item must be a dictionary")
                    
                    if 'depdid' not in item:
                        raise ValueError("Missing required field: depdid")
                    
                    dept_info = DepartmentInfo.from_dict(item)
                    department_infos.append(dept_info)
        
        except FileNotFoundError:
            raise FileNotFoundError(f"Orgs employees file not found: {file_path}")
        except yaml.YAMLError as e:
            raise RuntimeError(f"Invalid YAML format: {e}")
        except Exception as e:
            raise RuntimeError(f"Error parsing orgs employees file: {e}")
        
        return department_infos
    
    @staticmethod
    def get_all_members(department_infos: List[DepartmentInfo]) -> List[str]:
        """獲取所有成員 email"""
        members = set()
        for dept in department_infos:
            members.update(dept.members)
        return list(members)
    
    @staticmethod
    def get_department_by_member(department_infos: List[DepartmentInfo], member_email: str) -> List[str]:
        """獲取成員所屬的部門列表"""
        departments = []
        for dept in department_infos:
            if member_email in dept.members:
                departments.append(dept.depdit)
        return departments



class DataSourceValidator:
    """資料來源驗證器"""
    
    @staticmethod
    def validate_cluster_info(cluster_infos: List[ClusterInfo]) -> List[str]:
        """驗證 cluster info 資料"""
        errors = []
        
        if not cluster_infos:
            errors.append("No cluster info data found")
            return errors
        
        # 檢查重複的 site|product|prodsuite 組合
        seen = set()
        for info in cluster_infos:
            key = f"{info.site}|{info.product}|{info.prodsuite}"
            if key in seen:
                errors.append(f"Duplicate cluster info: {key}")
            seen.add(key)
        
        return errors
    
    @staticmethod
    def validate_department_info(department_infos: List[DepartmentInfo]) -> List[str]:
        """驗證部門資料"""
        errors = []
        
        if not department_infos:
            errors.append("No department info data found")
            return errors
        
        # 檢查重複的部門
        seen_depts = set()
        for dept in department_infos:
            if dept.depdit in seen_depts:
                errors.append(f"Duplicate department: {dept.depdit}")
            seen_depts.add(dept.depdit)
            
            # 檢查 email 格式
            for member in dept.members:
                if '@' not in member:
                    errors.append(f"Invalid email format '{member}' in department '{dept.depdit}'")
        
        return errors
    
    @staticmethod
    def validate_basic_data(cluster_infos: List[ClusterInfo],
                           department_infos: List[DepartmentInfo]) -> List[str]:
        """驗證基本資料"""
        errors = []
        
        # 驗證 cluster info 資料
        cluster_errors = DataSourceValidator.validate_cluster_info(cluster_infos)
        errors.extend(cluster_errors)
        
        # 驗證部門資料
        dept_errors = DataSourceValidator.validate_department_info(department_infos)
        errors.extend(dept_errors)
        
        return errors