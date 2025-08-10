#!/usr/bin/env python3
"""
Grafana RBAC CLI 工具

使用方式:
    python cli.py --env hq-test sync --cluster-info data/cluster-info.txt --orgs-employees data/orgs_employees.yaml
    python cli.py --env jp-test validate
    python cli.py list-envs
"""

import argparse
import sys
import os
import logging
import json
from pathlib import Path
from typing import Dict, Any, Optional

# 添加 src 目錄到 Python 路徑
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from src.rbac_manager import RBACManager, DiffCalculator


def setup_logging(verbose: bool = False) -> None:
    """設定日誌"""
    level = logging.DEBUG if verbose else logging.INFO
    
    logging.basicConfig(
        level=level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # 減少第三方庫的日誌級別
    logging.getLogger('requests').setLevel(logging.WARNING)
    logging.getLogger('urllib3').setLevel(logging.WARNING)


def print_json(data: Dict[str, Any], indent: int = 2) -> None:
    """格式化輸出 JSON"""
    print(json.dumps(data, indent=indent, ensure_ascii=False))


def print_validation_result(result: Any) -> None:
    """輸出驗證結果"""
    if result.valid:
        print("✅ Validation passed")
    else:
        print("❌ Validation failed")
        for error in result.errors:
            print(f"  Error: {error}")
        
        if hasattr(result, 'warnings') and result.warnings:
            for warning in result.warnings:
                print(f"  Warning: {warning}")


def print_sync_result(result: Any) -> None:
    """輸出同步結果"""
    if result.success:
        print("✅ Sync completed successfully")
        print(f"  Environment: {result.environment}")
        print(f"  Prod suites synced: {result.prod_suites_synced}")
        print(f"  Teams synced: {result.teams_synced}")
        print(f"  Folders synced: {result.folders_synced}")
    else:
        print("❌ Sync failed")
        print(f"  Environment: {result.environment}")
        for error in result.errors:
            print(f"  Error: {error}")
        
        if result.warnings:
            for warning in result.warnings:
                print(f"  Warning: {warning}")


def cmd_list_environments(args: argparse.Namespace) -> int:
    """列出所有環境"""
    try:
        rbac_manager = RBACManager(args.config_root)
        environments = rbac_manager.list_environments()
        
        if not environments:
            print("No environments found")
            return 0
        
        print("Available environments:")
        for env in environments:
            status_icon = "✅" if env['valid'] else "❌"
            print(f"  {status_icon} {env['environment']}")
            
            if not env['valid']:
                for error in env['errors']:
                    print(f"    Error: {error}")
        
        return 0
    
    except Exception as e:
        print(f"Error listing environments: {e}")
        return 1


def cmd_validate(args: argparse.Namespace) -> int:
    """驗證配置和資料來源"""
    try:
        rbac_manager = RBACManager(args.config_root)
        
        # 驗證環境配置
        print(f"Validating environment: {args.environment}")
        env_result = rbac_manager.validate_environment_config(args.environment)
        print_validation_result(env_result)
        
        if not env_result.valid:
            return 1
        
        # 驗證資料來源（如果提供）
        if args.cluster_info and args.orgs_employees:
            print(f"Validating data sources:")
            print(f"  Cluster info: {args.cluster_info}")
            print(f"  Orgs employees: {args.orgs_employees}")
            
            data_result = rbac_manager.validate_data_sources(
                args.cluster_info, args.orgs_employees
            )
            print_validation_result(data_result)
            
            if not data_result.valid:
                return 1
        
        # 測試 Grafana 連接
        print(f"Testing Grafana connection...")
        connection_result = rbac_manager.test_grafana_connection(args.environment)
        
        if connection_result['status'] == 'connected':
            print("✅ Grafana connection successful")
            print(f"  Version: {connection_result.get('version', 'unknown')}")
        else:
            print("❌ Grafana connection failed")
            print(f"  Error: {connection_result.get('error', 'Unknown error')}")
            return 1
        
        return 0
    
    except Exception as e:
        print(f"Validation error: {e}")
        return 1


def cmd_sync(args: argparse.Namespace) -> int:
    """同步 RBAC 設定到 Grafana"""
    try:
        rbac_manager = RBACManager(args.config_root)
        
        print(f"Syncing to environment: {args.environment}")
        if args.dry_run:
            print("🔍 DRY RUN MODE - No changes will be made")
        
        result = rbac_manager.sync_to_grafana(
            args.environment,
            args.cluster_info,
            args.orgs_employees,
            dry_run=args.dry_run
        )
        
        print_sync_result(result)
        
        return 0 if result.success else 1
    
    except Exception as e:
        print(f"Sync error: {e}")
        return 1


def cmd_status(args: argparse.Namespace) -> int:
    """查看同步狀態"""
    try:
        rbac_manager = RBACManager(args.config_root)
        
        print(f"Checking status for environment: {args.environment}")
        status = rbac_manager.get_sync_status(
            args.environment,
            args.cluster_info,
            args.orgs_employees
        )
        
        if 'error' in status:
            print(f"❌ Error getting status: {status['error']}")
            return 1
        
        # 連接狀態
        conn_status = status['connection_status']
        if conn_status['status'] == 'connected':
            print(f"✅ Grafana connected (v{conn_status.get('version', 'unknown')})")
        else:
            print(f"❌ Grafana connection failed: {conn_status.get('error', 'Unknown')}")
        
        # 產品套件狀態
        print("\nProd Suites Status:")
        for suite_name, suite_status in status['prod_suites'].items():
            org_icon = "✅" if suite_status['org_exists'] else "❌"
            print(f"  {org_icon} {suite_name} (org_id: {suite_status['org_id']})")
            
            # 團隊狀態
            print("    Teams:")
            for team in suite_status['teams_status']:
                team_icon = "✅" if team['exists'] else "❌"
                print(f"      {team_icon} {team['name']} ({team['member_count']} members)")
            
            # 資料夾狀態
            print("    Folders:")
            for folder in suite_status['folders_status']:
                folder_icon = "✅" if folder['exists'] else "❌"
                print(f"      {folder_icon} {folder['name']} (uid: {folder['uid']})")
        
        return 0
    
    except Exception as e:
        print(f"Status error: {e}")
        return 1


def cmd_diff(args: argparse.Namespace) -> int:
    """比較本地配置與 Grafana 的差異"""
    try:
        rbac_manager = RBACManager(args.config_root)
        diff_calculator = DiffCalculator(rbac_manager)
        
        print(f"Calculating diff for environment: {args.environment}")
        diff = diff_calculator.calculate_diff(
            args.environment,
            args.cluster_info,
            args.orgs_employees
        )
        
        if 'error' in diff:
            print(f"❌ Error calculating diff: {diff['error']}")
            return 1
        
        if not diff['changes_needed']:
            print("✅ No changes needed - local config matches Grafana")
            return 0
        
        print("📋 Changes needed:")
        
        for suite_name, suite_diff in diff['prod_suites'].items():
            if not suite_diff['has_changes']:
                continue
            
            print(f"\n  {suite_name}:")
            
            if suite_diff['org_needs_creation']:
                print("    📁 Organization needs to be created")
            
            for team_name, team_diff in suite_diff['teams'].items():
                if team_diff['has_changes']:
                    if team_diff['needs_creation']:
                        print(f"    👥 Team '{team_name}' needs to be created")
                    else:
                        local_count = team_diff['member_count_local']
                        remote_count = team_diff['member_count_remote']
                        print(f"    👥 Team '{team_name}' member count: {remote_count} → {local_count}")
            
            for folder_name, folder_diff in suite_diff['folders'].items():
                if folder_diff['has_changes']:
                    if folder_diff['needs_creation']:
                        print(f"    📂 Folder '{folder_name}' needs to be created")
        
        return 0
    
    except Exception as e:
        print(f"Diff error: {e}")
        return 1


def cmd_show_mappings(args: argparse.Namespace) -> int:
    """顯示當前的映射配置"""
    try:
        rbac_manager = RBACManager(args.config_root)
        
        print(f"Mappings for environment: {args.environment}")
        mappings = rbac_manager.show_mappings(args.environment)
        
        if 'error' in mappings:
            print(f"❌ Error getting mappings: {mappings['error']}")
            return 1
        
        if not mappings['mappings']:
            print("No mappings found")
            return 0
        
        print("\nDepartment → ProdSuite mappings:")
        for depdit, config in mappings['mappings'].items():
            print(f"  {depdit}:")
            print(f"    Grafana team: {config['grafana_team']}")
            print(f"    Default role: {config['default_role']}")
            
            if config['prodsuite']:
                print(f"    ProdSuite: {config['prodsuite']}")
            elif config['prodsuites']:
                print(f"    ProdSuites: {', '.join(config['prodsuites'])}")
        
        return 0
    
    except Exception as e:
        print(f"Mappings error: {e}")
        return 1


def cmd_user_permissions(args: argparse.Namespace) -> int:
    """查看用戶權限"""
    try:
        rbac_manager = RBACManager(args.config_root)
        
        print(f"Getting permissions for user: {args.user_email}")
        permissions = rbac_manager.get_user_permissions(
            args.user_email,
            args.environment,
            args.cluster_info,
            args.orgs_employees
        )
        
        if 'error' in permissions:
            print(f"❌ Error getting permissions: {permissions['error']}")
            return 1
        
        print(f"Permissions for {permissions['user_email']} in {permissions['environment']}:")
        
        user_perms = permissions['permissions']
        
        if user_perms['prodsuites']:
            print("\n  ProdSuite permissions:")
            for suite, role in user_perms['prodsuites'].items():
                print(f"    {suite}: {role}")
        
        if user_perms['teams']:
            print("\n  Team memberships:")
            for team, role in user_perms['teams'].items():
                print(f"    {team}: {role}")
        
        if user_perms['products']:
            print("\n  Product access:")
            for product, role in user_perms['products'].items():
                print(f"    {product}: {role}")
        
        if not any(user_perms.values()):
            print("  No permissions found for this user")
        
        return 0
    
    except Exception as e:
        print(f"User permissions error: {e}")
        return 1


def cmd_sync_dashboards(args: argparse.Namespace) -> int:
    """同步儀表板從主組織到其他組織"""
    try:
        rbac_manager = RBACManager(args.config_root)
        
        main_org_name = getattr(args, 'main_org', 'Main')
        print(f"Syncing dashboards from '{main_org_name}' organization to all other organizations")
        print(f"Environment: {args.environment}")
        
        if args.dry_run:
            print("🔍 DRY RUN MODE - Would sync dashboards")
            # 獲取狀態來顯示將會執行的操作
            status = rbac_manager.get_dashboard_sync_status(args.environment, main_org_name)
            
            if 'error' in status:
                print(f"❌ Error getting dashboard status: {status['error']}")
                return 1
            
            main_org = status['main_org']
            print(f"📊 Source: {main_org['name']} (ID: {main_org['id']}, {main_org['dashboard_count']} dashboards)")
            
            print("\n📋 Target organizations:")
            for org_name, org_data in status['target_orgs'].items():
                if 'error' in org_data:
                    print(f"  ❌ {org_name}: {org_data['error']}")
                else:
                    missing_count = len(org_data['missing_dashboards'])
                    sync_pct = org_data['sync_percentage']
                    print(f"  📁 {org_name}: {sync_pct:.1f}% synced, {missing_count} dashboards to copy")
            
            return 0
        
        # 執行實際同步
        result = rbac_manager.sync_dashboards_from_main_org(args.environment, main_org_name)
        
        if result['success']:
            print("✅ Dashboard sync completed successfully")
            print(f"  Environment: {args.environment}")
            print(f"  Main org ID: {result['main_org_id']}")
            print(f"  Target orgs synced: {result['target_orgs_synced']}")
            print(f"  Total dashboards copied: {result['total_dashboards_copied']}")
            
            # 顯示詳細資訊
            for org_name, details in result['sync_details'].items():
                if details['success']:
                    print(f"  ✅ {org_name}: {details['dashboards_copied']} dashboards copied")
                else:
                    print(f"  ❌ {org_name}: Failed ({len(details['errors'])} errors)")
        else:
            print("❌ Dashboard sync failed")
            print(f"  Environment: {args.environment}")
            for error in result['errors']:
                print(f"  Error: {error}")
        
        return 0 if result['success'] else 1
    
    except Exception as e:
        print(f"Dashboard sync error: {e}")
        return 1


def cmd_dashboard_status(args: argparse.Namespace) -> int:
    """查看儀表板同步狀態"""
    try:
        rbac_manager = RBACManager(args.config_root)
        
        main_org_name = getattr(args, 'main_org', 'Main')
        print(f"Dashboard sync status for environment: {args.environment}")
        print(f"Main organization: {main_org_name}")
        
        status = rbac_manager.get_dashboard_sync_status(args.environment, main_org_name)
        
        if 'error' in status:
            print(f"❌ Error getting status: {status['error']}")
            return 1
        
        # 主組織資訊
        main_org = status['main_org']
        print(f"\n📊 Main Organization: {main_org['name']}")
        print(f"  ID: {main_org['id']}")
        print(f"  Dashboard count: {main_org['dashboard_count']}")
        
        if not status['target_orgs']:
            print("\nNo target organizations found")
            return 0
        
        # 目標組織狀態
        print("\n📋 Target Organizations:")
        for org_name, org_data in status['target_orgs'].items():
            if 'error' in org_data:
                print(f"  ❌ {org_name}: {org_data['error']}")
                continue
            
            sync_pct = org_data['sync_percentage']
            matched = org_data['matched_dashboards']
            total_target = org_data['dashboard_count']
            missing = org_data['missing_dashboards']
            
            status_icon = "✅" if sync_pct == 100 else "⚠️" if sync_pct >= 50 else "❌"
            print(f"  {status_icon} {org_name} (ID: {org_data['id']})")
            print(f"    Sync status: {sync_pct:.1f}% ({matched}/{main_org['dashboard_count']})")
            print(f"    Target org dashboards: {total_target}")
            
            if missing:
                print(f"    Missing dashboards: {len(missing)}")
                if args.verbose:
                    for missing_db in missing[:5]:  # Show first 5
                        print(f"      - {missing_db['title']} ({missing_db['uid']})")
                    if len(missing) > 5:
                        print(f"      ... and {len(missing) - 5} more")
        
        return 0
    
    except Exception as e:
        print(f"Dashboard status error: {e}")
        return 1


def create_parser() -> argparse.ArgumentParser:
    """建立命令列參數解析器"""
    parser = argparse.ArgumentParser(
        description="Grafana RBAC 管理工具",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument(
        '--config-root',
        default='config',
        help='配置檔案根目錄 (預設: config)'
    )
    
    parser.add_argument(
        '-v', '--verbose',
        action='store_true',
        help='詳細輸出'
    )
    
    parser.add_argument(
        '--env', '--environment',
        dest='environment',
        help='目標環境名稱'
    )
    
    subparsers = parser.add_subparsers(dest='command', help='可用命令')
    
    # list-envs 命令
    list_parser = subparsers.add_parser('list-envs', help='列出所有可用環境')
    
    # validate 命令
    validate_parser = subparsers.add_parser('validate', help='驗證配置和資料來源')
    validate_parser.add_argument('--cluster-info', help='cluster-info.txt 檔案路徑')
    validate_parser.add_argument('--orgs-employees', help='orgs_employees.yaml 檔案路徑')
    
    # sync 命令
    sync_parser = subparsers.add_parser('sync', help='同步 RBAC 設定到 Grafana')
    sync_parser.add_argument('--cluster-info', required=True, help='cluster-info.txt 檔案路徑')
    sync_parser.add_argument('--orgs-employees', required=True, help='orgs_employees.yaml 檔案路徑')
    sync_parser.add_argument('--dry-run', action='store_true', help='預覽模式，不實際執行')
    
    # status 命令
    status_parser = subparsers.add_parser('status', help='查看同步狀態')
    status_parser.add_argument('--cluster-info', required=True, help='cluster-info.txt 檔案路徑')
    status_parser.add_argument('--orgs-employees', required=True, help='orgs_employees.yaml 檔案路徑')
    
    # diff 命令
    diff_parser = subparsers.add_parser('diff', help='比較本地配置與 Grafana 的差異')
    diff_parser.add_argument('--cluster-info', required=True, help='cluster-info.txt 檔案路徑')
    diff_parser.add_argument('--orgs-employees', required=True, help='orgs_employees.yaml 檔案路徑')
    
    # show-mappings 命令
    mappings_parser = subparsers.add_parser('show-mappings', help='顯示部門映射配置')
    
    # user-permissions 命令
    user_parser = subparsers.add_parser('user-permissions', help='查看用戶權限')
    user_parser.add_argument('--user-email', required=True, help='用戶 email')
    user_parser.add_argument('--cluster-info', required=True, help='cluster-info.txt 檔案路徑')
    user_parser.add_argument('--orgs-employees', required=True, help='orgs_employees.yaml 檔案路徑')
    
    # sync-dashboards 命令
    sync_dashboards_parser = subparsers.add_parser('sync-dashboards', help='從主組織同步儀表板到其他組織')
    sync_dashboards_parser.add_argument('--main-org', default='Main', help='主組織名稱 (預設: Main)')
    sync_dashboards_parser.add_argument('--dry-run', action='store_true', help='預覽模式，不實際執行')
    
    # dashboard-status 命令
    dashboard_status_parser = subparsers.add_parser('dashboard-status', help='查看儀表板同步狀態')
    dashboard_status_parser.add_argument('--main-org', default='Main', help='主組織名稱 (預設: Main)')
    
    return parser


def main() -> int:
    """主函數"""
    parser = create_parser()
    args = parser.parse_args()
    
    setup_logging(args.verbose)
    
    if not args.command:
        parser.print_help()
        return 1
    
    # 檢查需要環境參數的命令
    environment_required_commands = [
        'validate', 'sync', 'status', 'diff', 'show-mappings', 'user-permissions',
        'sync-dashboards', 'dashboard-status'
    ]
    
    if args.command in environment_required_commands and not args.environment:
        print(f"Error: --env is required for '{args.command}' command")
        return 1
    
    # 檢查檔案是否存在
    if hasattr(args, 'cluster_info') and args.cluster_info:
        if not Path(args.cluster_info).exists():
            print(f"Error: Cluster info file not found: {args.cluster_info}")
            return 1
    
    if hasattr(args, 'orgs_employees') and args.orgs_employees:
        if not Path(args.orgs_employees).exists():
            print(f"Error: Orgs employees file not found: {args.orgs_employees}")
            return 1
    
    # 執行命令
    command_handlers = {
        'list-envs': cmd_list_environments,
        'validate': cmd_validate,
        'sync': cmd_sync,
        'status': cmd_status,
        'diff': cmd_diff,
        'show-mappings': cmd_show_mappings,
        'user-permissions': cmd_user_permissions,
        'sync-dashboards': cmd_sync_dashboards,
        'dashboard-status': cmd_dashboard_status,
    }
    
    handler = command_handlers.get(args.command)
    if handler:
        return handler(args)
    else:
        print(f"Unknown command: {args.command}")
        return 1


if __name__ == '__main__':
    sys.exit(main())