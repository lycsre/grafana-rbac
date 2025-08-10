# Azure DevOps 設定指南

本文檔說明如何在 Azure DevOps 中設定 Grafana RBAC GitOps 管道。

## 📋 前置需求

- Azure DevOps 專案管理權限
- 各環境的 Grafana 實例和 API 金鑰
- Git 儲存庫存取權限

## 🔧 初始設定步驟

### 1. 建立 Azure DevOps 專案

1. 登入 [Azure DevOps](https://dev.azure.com)
2. 建立新專案或使用既有專案
3. 確保專案啟用了 **Pipelines** 服務

### 2. 匯入程式碼儲存庫

```bash
# 將現有的 grafana-rbac 儲存庫匯入到 Azure DevOps
git clone https://github.com/your-org/grafana-rbac.git
cd grafana-rbac
git remote add azure https://dev.azure.com/your-org/your-project/_git/grafana-rbac
git push azure main
```

### 3. 設定變數群組 (Variable Groups)

前往 **Pipelines > Library** 建立以下變數群組：

#### 3.1 grafana-rbac-test-secrets
```yaml
變數名稱                    值                      安全性
GRAFANA_HQ_TEST_API_KEY    eyJ0eXAiOiJKV...       🔒 Secret
GRAFANA_JP_TEST_API_KEY    eyJ0eXAiOiJKV...       🔒 Secret
TEAMS_WEBHOOK_URL          https://outlook...     🔒 Secret (可選)
NOTIFICATION_EMAIL_LIST    team@company.com       普通變數
```

#### 3.2 grafana-rbac-staging-secrets
```yaml
變數名稱                    值                      安全性
GRAFANA_HQ_STAG_API_KEY    eyJ0eXAiOiJKV...       🔒 Secret
GRAFANA_JP_STAG_API_KEY    eyJ0eXAiOiJKV...       🔒 Secret
TEAMS_WEBHOOK_URL          https://outlook...     🔒 Secret (可選)
NOTIFICATION_EMAIL_LIST    team@company.com       普通變數
```

#### 3.3 grafana-rbac-production-secrets
```yaml
變數名稱                    值                      安全性
GRAFANA_HQ_PROD_API_KEY    eyJ0eXAiOiJKV...       🔒 Secret
GRAFANA_JP_PROD_API_KEY    eyJ0eXAiOiJKV...       🔒 Secret
TEAMS_WEBHOOK_URL          https://outlook...     🔒 Secret (可選)
SLACK_WEBHOOK_URL          https://hooks.slack... 🔒 Secret (可選)
NOTIFICATION_EMAIL_LIST    prod-team@company.com  普通變數
SMTP_SERVER                smtp.company.com       普通變數 (可選)
SMTP_FROM                  noreply@company.com    普通變數 (可選)
SMTP_USERNAME              smtp_user              🔒 Secret (可選)
SMTP_PASSWORD              smtp_pass              🔒 Secret (可選)
```

### 4. 建立管道 (Pipeline)

1. 前往 **Pipelines > Pipelines**
2. 點選 **New pipeline**
3. 選擇程式碼來源 (Azure Repos Git)
4. 選擇儲存庫：`grafana-rbac`
5. 選擇 **Existing Azure Pipelines YAML file**
6. 路徑：`/azure-pipelines.yml`
7. 點選 **Continue** 然後 **Run**

### 5. 設定環境 (Environments)

前往 **Pipelines > Environments** 建立以下環境：

#### 5.1 grafana-rbac-staging
- **名稱**: `grafana-rbac-staging`
- **描述**: Grafana RBAC Staging Environment
- **核准設定**: 
  - ✅ 需要核准
  - 核准者: Staging 環境管理員
  - 逾時: 24 小時

#### 5.2 grafana-rbac-production
- **名稱**: `grafana-rbac-production`
- **描述**: Grafana RBAC Production Environment
- **核准設定**: 
  - ✅ 需要核准
  - 核准者: 生產環境管理員 (至少 2 人)
  - 逾時: 48 小時

## 🔐 API 金鑰建立

### Grafana API 金鑰建立步驟

1. 登入各環境的 Grafana 實例
2. 前往 **Configuration > API Keys**
3. 點選 **New API Key**
4. 設定如下：
   - **Key name**: `Azure-DevOps-RBAC-{Environment}`
   - **Role**: `Admin`
   - **Time to live**: `Never` (或依組織政策)
5. 點選 **Add** 並複製產生的金鑰
6. 將金鑰加入對應的 Azure DevOps 變數群組

### API 金鑰命名慣例

```
環境              API 金鑰名稱                     Azure DevOps 變數
hq-test          Azure-DevOps-RBAC-HQ-Test      GRAFANA_HQ_TEST_API_KEY
hq-stag          Azure-DevOps-RBAC-HQ-Stag      GRAFANA_HQ_STAG_API_KEY
hq-prod          Azure-DevOps-RBAC-HQ-Prod      GRAFANA_HQ_PROD_API_KEY
jp-test          Azure-DevOps-RBAC-JP-Test      GRAFANA_JP_TEST_API_KEY
jp-stag          Azure-DevOps-RBAC-JP-Stag      GRAFANA_JP_STAG_API_KEY
jp-prod          Azure-DevOps-RBAC-JP-Prod      GRAFANA_JP_PROD_API_KEY
```

## 📬 通知設定

### Teams 通知設定

1. 在 Teams 中建立 **Incoming Webhook**：
   - 前往目標 Teams 頻道
   - 點選 **...** > **Connectors**
   - 搜尋並設定 **Incoming Webhook**
   - 複製 webhook URL

2. 將 webhook URL 加入變數群組：
   - 變數名稱：`TEAMS_WEBHOOK_URL`
   - 值：`https://outlook.office.com/webhook/...`
   - 標記為 🔒 Secret

### Slack 通知設定

1. 建立 Slack Webhook：
   - 前往 [Slack API](https://api.slack.com/apps)
   - 建立新應用程式
   - 啟用 **Incoming Webhooks**
   - 複製 webhook URL

2. 將 webhook URL 加入生產環境變數群組：
   - 變數名稱：`SLACK_WEBHOOK_URL`
   - 值：`https://hooks.slack.com/services/...`
   - 標記為 🔒 Secret

### Email 通知設定

如果組織有 SMTP 伺服器，可設定 email 通知：

```yaml
SMTP_SERVER: "smtp.company.com"
SMTP_PORT: "587"                    # 可選，預設 587
SMTP_FROM: "noreply@company.com"
SMTP_USERNAME: "smtp_user"          # 🔒 Secret
SMTP_PASSWORD: "smtp_password"      # 🔒 Secret
NOTIFICATION_EMAIL_LIST: "team1@company.com;team2@company.com"
```

## 🚀 管道觸發設定

### 自動觸發

管道會在以下情況自動觸發：

- **分支**: `main`
- **路徑變更**:
  - `config/*`
  - `src/*`
  - `cli.py`
  - `requirements.txt`

### 手動觸發

可以手動觸發管道：

1. 前往 **Pipelines > Pipelines**
2. 選擇 `Grafana RBAC GitOps` 管道
3. 點選 **Run pipeline**
4. 選擇分支和提交
5. 點選 **Run**

## 📊 監控和除錯

### 管道執行監控

1. 前往 **Pipelines > Pipelines**
2. 點選管道執行紀錄
3. 查看各階段執行狀況：
   - ✅ **Config Validation**: 配置驗證
   - ✅ **Deploy to TEST**: 測試環境部署
   - ⏸️ **Deploy to STAGING**: 等待核准
   - ⏸️ **Deploy to PRODUCTION**: 等待核准
   - 📬 **Post Deployment**: 通知發送

### 常見問題排除

#### 1. API 金鑰無效
```
錯誤: 401 Unauthorized
解決: 檢查 API 金鑰是否正確，是否有足夠權限
```

#### 2. 網路連接問題
```
錯誤: Connection timeout
解決: 檢查 Grafana URL 是否正確，網路是否暢通
```

#### 3. 配置語法錯誤
```
錯誤: YAML syntax error
解決: 檢查 config/ 目錄下 YAML 檔案語法
```

#### 4. 權限不足
```
錯誤: 403 Forbidden
解決: 確認 API 金鑰具有 Admin 權限
```

### 除錯技巧

1. **啟用詳細日誌**：
   - 在管道執行時查看詳細步驟輸出
   - 檢查 `python cli.py -v` 的輸出

2. **使用 dry-run 模式**：
   - 管道會自動先執行 dry-run
   - 檢查 dry-run 輸出確認變更內容

3. **本地測試**：
   ```bash
   # 在本地測試配置
   python cli.py --env hq-test validate \
     --cluster-info test/data/cluster-info.txt \
     --orgs-employees test/data/orgs_employees.yaml
   python cli.py --env hq-test sync --dry-run \
     --cluster-info test/data/cluster-info.txt \
     --orgs-employees test/data/orgs_employees.yaml
   ```

## 🔄 維護作業

### 定期檢查項目

1. **API 金鑰輪替** (建議每 3-6 個月)：
   - 建立新的 API 金鑰
   - 更新變數群組中的值
   - 刪除舊的 API 金鑰

2. **管道效能監控**：
   - 檢查執行時間趨勢
   - 監控失敗率
   - 檢視資源使用狀況

3. **權限審計**：
   - 定期檢查環境核准者清單
   - 確認變數群組存取權限
   - 檢查 API 金鑰權限範圍

### 備份和復原

1. **管道配置備份**：
   - 定期匯出管道設定
   - 備份變數群組設定

2. **災難復原計畫**：
   - 準備替代的 Azure DevOps 專案
   - 文檔化緊急復原程序

## 📚 相關資源

- [Azure DevOps Pipelines 文檔](https://docs.microsoft.com/en-us/azure/devops/pipelines/)
- [YAML 管道語法參考](https://docs.microsoft.com/en-us/azure/devops/pipelines/yaml-schema)
- [變數群組文檔](https://docs.microsoft.com/en-us/azure/devops/pipelines/library/variable-groups)
- [環境和部署文檔](https://docs.microsoft.com/en-us/azure/devops/pipelines/process/environments)