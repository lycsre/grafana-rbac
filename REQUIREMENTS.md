# Grafana RBAC 系統需求規格文檔

## 📋 專案概述

建立一個基於 Python 的 Grafana RBAC (Role-Based Access Control) 管理系統，支援 GitOps 工作流程和 Azure Pipeline 自動化部署。

## 🎯 核心需求

### 1. 資料結構映射
- **Department (depdit)** → **Grafana Team** → **Grafana Organization (ProdSuite)**
- **Product** → **Grafana Folder**
- 支援階層式權限繼承和管理

### 2. 資料來源整合
- **cluster-info.txt**: `site|product|prodsuite` 格式的產品資訊
- **orgs_employees.yaml**: 部門成員資料
  ```yaml
  {
    "org":
    - depdid: "department-A"
      members: ["user1@company.com", "user2@company.com"]
  }
  ```

### 3. GitOps 配置管理
- 所有 RBAC 配置以程式碼形式管理
- 支援多環境配置 (test, staging, production)
- 聲明式的權限映射規則
- 版本控制和變更追蹤

### 4. Azure Pipeline 整合
實現 **4 階段部署流程**:
1. **Config Validation**: 配置驗證
2. **Deploy to TEST**: 同步到測試環境
3. **Deploy to STAGING**: 同步到預備環境 (需手動核准)
4. **Deploy to PRODUCTION**: 同步到生產環境 (需手動核准)

## 🏗️ 系統架構

### 環境層級
```
Global Config → Environment Config → Local Override
```

**支援環境:**
- `hq-test`: HQ 測試環境
- `hq-stag`: HQ 預備環境  
- `hq-prod`: HQ 生產環境
- `jp-test`: Japan 測試環境
- `jp-stag`: Japan 預備環境
- `jp-prod`: Japan 生產環境

### 權限映射邏輯
```yaml
depdit_mappings:
  finance:                    # 部門名稱
    prodsuite: finance-suite  # 對應產品套件
    grafana_team: finance-team # Grafana 團隊
    default_role: editor      # 預設角色
  
  data:                       # 跨部門團隊
    prodsuites: [finance-suite, marketing-suite]
    grafana_team: data-team
    default_role: viewer
  
  admin:                      # 管理員
    prodsuites: "*"           # 所有產品套件
    grafana_team: admin-team
    default_role: admin
```

## 📁 專案結構

```
grafana-rbac/
├── src/                           # Python 核心模組
│   ├── models.py                  # 資料模型
│   ├── parsers.py                 # 檔案解析器
│   ├── config_loader.py           # 配置管理
│   ├── grafana_client.py          # Grafana API 客戶端
│   └── rbac_manager.py            # 核心業務邏輯
├── config/                        # 權限配置管理
│   ├── hq-test/                   # HQ 測試環境
│   │   ├── prodsuite-a.yaml       # ProdSuite A 權限設定
│   │   └── prodsuite-b.yaml       # ProdSuite B 權限設定
│   ├── hq-stag/                   # HQ 預備環境
│   ├── hq-prod/                   # HQ 生產環境
│   ├── jp-test/                   # Japan 測試環境
│   ├── jp-stag/                   # Japan 預備環境
│   └── jp-prod/                   # Japan 生產環境
├── build/                         # 建置和部署配置
│   └── docker/                    # Docker 相關配置
│       └── grafana/               # Grafana 伺服器配置
│           ├── grafana.ini        # Grafana 主要配置
│           └── provisioning/      # 資料源配置
├── .azure/                        # Azure Pipeline
│   ├── pipelines/
│   │   ├── templates/             # Pipeline 範本
│   │   └── scripts/               # 部署腳本
│   └── azure-pipelines.yml       # 主 Pipeline 配置
├── test/                          # 測試和範例
│   ├── data/                      # 測試資料
│   └── test_rbac_integration.py   # 整合測試
├── cli.py                         # 命令列工具
├── docker-compose.yml             # 本地測試環境
└── requirements.txt               # Python 依賴
```

## 🔧 核心功能

### CLI 命令
```bash
# 環境管理
python cli.py list-envs                    # 列出可用環境
python cli.py --env hq-test validate \     # 驗證配置
  --cluster-info test/data/cluster-info.txt \  
  --orgs-employees test/data/orgs_employees.yaml

# 同步操作  
python cli.py --env hq-test sync --dry-run \   # 預覽同步
  --cluster-info test/data/cluster-info.txt \  
  --orgs-employees test/data/orgs_employees.yaml
python cli.py --env hq-test sync \             # 執行同步
  --cluster-info test/data/cluster-info.txt \  
  --orgs-employees test/data/orgs_employees.yaml

# 狀態查詢
python cli.py --env hq-test status \           # 查看狀態
  --cluster-info test/data/cluster-info.txt \  
  --orgs-employees test/data/orgs_employees.yaml
python cli.py --env hq-test diff \             # 比較差異
  --cluster-info test/data/cluster-info.txt \  
  --orgs-employees test/data/orgs_employees.yaml
python cli.py --env hq-test show-mappings      # 顯示映射

# 權限查詢
python cli.py --env hq-test user-permissions \  # 查看用戶權限
  --user-email user@company.com \  
  --cluster-info test/data/cluster-info.txt \  
  --orgs-employees test/data/orgs_employees.yaml
```

### Azure Pipeline 功能
- **自動觸發**: main 分支 config/ 變更時觸發
- **階段依賴**: 前一階段成功才能進入下一階段
- **手動核准**: STAGING 和 PRODUCTION 需要人工核准
- **並行部署**: 相同階層環境可並行處理
- **通知整合**: Teams/Slack/Email 通知支援
- **失敗處理**: 任一階段失敗時停止整個管道

## 🔐 安全和權限

### 機密管理
- Azure DevOps 變數群組管理 API keys
- 環境變數覆蓋機制
- 不同環境隔離的認證

### 權限層級
- **Admin**: 完全管理權限
- **Editor**: 可建立和編輯儀表板
- **Viewer**: 只能查看儀表板

### 變數群組配置
```yaml
# grafana-rbac-test-secrets
GRAFANA_HQ_TEST_API_KEY: "eyJ..."
GRAFANA_JP_TEST_API_KEY: "eyJ..."

# grafana-rbac-staging-secrets  
GRAFANA_HQ_STAG_API_KEY: "eyJ..."
GRAFANA_JP_STAG_API_KEY: "eyJ..."

# grafana-rbac-production-secrets
GRAFANA_HQ_PROD_API_KEY: "eyJ..."
GRAFANA_JP_PROD_API_KEY: "eyJ..."
```

## 🚀 部署流程

### GitOps 工作流程
1. **配置變更**: 修改 `config/` 目錄下的 YAML 檔案
2. **Pull Request**: 提交 PR 到 main 分支
3. **自動觸發**: PR 合併後觸發 Azure Pipeline
4. **階段部署**: 依序通過 TEST → STAGING → PRODUCTION
5. **通知報告**: 每階段完成後發送通知和報告

### 手動核准點
- **STAGING 部署前**: 需要核准進入預備環境
- **PRODUCTION 部署前**: 需要核准進入生產環境

## 📊 監控和報告

### 同步狀態監控
- Grafana 連接狀態
- 組織/團隊/資料夾同步狀態
- 權限映射正確性檢查

### 報告生成
- **同步報告**: 每次同步的詳細結果
- **健康檢查報告**: 環境健康狀態
- **權限審計報告**: 用戶權限分析

## 🧪 測試策略

### 本地測試
- Docker Compose 本地測試環境
- 整合測試套件
- 配置驗證測試

### Pipeline 測試
- 配置語法驗證
- 資料一致性檢查
- 連接測試和健康檢查

## 📚 相關文檔

- `README.md`: 使用說明和快速開始
- `docs/azure-devops-setup.md`: Azure DevOps 設定指南
- `docs/variable-groups.md`: 變數群組配置說明
- `docs/deployment-guide.md`: 部署流程詳細指南

## ✅ 驗收條件

1. ✅ **資料解析**: 正確解析 cluster-info.txt 和 orgs_employees.yaml
2. ✅ **權限映射**: 準確映射 depdit → team → prodsuite → product
3. ✅ **Grafana 同步**: 成功建立 org/team/folder 和設定權限
4. ✅ **多環境支援**: 支援 6 個不同環境的配置和部署
5. ✅ **CLI 工具**: 提供完整的命令列管理介面
6. ✅ **Azure Pipeline**: 實現 4 階段自動化部署流程
7. ⏳ **通知整合**: 支援 Teams/Slack/Email 通知
8. ⏳ **錯誤處理**: 完善的錯誤處理和回滾機制
9. ⏳ **文檔完整**: 提供完整的安裝和使用文檔

## 🔄 未來擴展

- 支援更多 Grafana 資源類型 (儀表板範本、告警規則)
- 整合其他身份認證系統 (LDAP, Active Directory)
- 支援更複雜的權限繼承規則
- 提供 Web UI 管理介面
- 支援多個 Grafana 實例管理

---

**最後更新**: 2024-12-19  
**版本**: 1.0  
**狀態**: 核心功能已完成，正在完善環境配置和文檔