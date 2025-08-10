# Azure DevOps 變數群組管理指南

本文檔詳細說明 Grafana RBAC 專案中變數群組的設定、管理和最佳實踐。

## 📋 變數群組概覽

變數群組用於集中管理不同環境的機密資訊和配置參數，確保管道執行時的安全性和靈活性。

### 變數群組架構

```
grafana-rbac-test-secrets     → TEST 環境 (hq-test, jp-test)
grafana-rbac-staging-secrets  → STAGING 環境 (hq-stag, jp-stag)  
grafana-rbac-production-secrets → PRODUCTION 環境 (hq-prod, jp-prod)
```

## 🔐 變數群組詳細設定

### 1. grafana-rbac-test-secrets

**用途**: 測試環境的 API 金鑰和配置
**管道階段**: Deploy to TEST

| 變數名稱 | 類型 | 必要性 | 描述 |
|---------|------|-------|------|
| `GRAFANA_HQ_TEST_API_KEY` | Secret | ✅ 必要 | HQ 測試環境 Grafana API 金鑰 |
| `GRAFANA_JP_TEST_API_KEY` | Secret | ✅ 必要 | Japan 測試環境 Grafana API 金鑰 |
| `TEAMS_WEBHOOK_URL` | Secret | 🔶 可選 | Teams 通知 Webhook URL |
| `NOTIFICATION_EMAIL_LIST` | Variable | 🔶 可選 | 通知郵件清單 (分號分隔) |
| `TEST_DATA_OVERRIDE` | Variable | 🔶 可選 | 是否使用測試資料覆蓋 |

**範例設定**:
```yaml
GRAFANA_HQ_TEST_API_KEY: "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9..."  # Secret
GRAFANA_JP_TEST_API_KEY: "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9..."  # Secret
TEAMS_WEBHOOK_URL: "https://outlook.office.com/webhook/..."          # Secret
NOTIFICATION_EMAIL_LIST: "dev-team@company.com;qa-team@company.com"  # Variable
TEST_DATA_OVERRIDE: "true"                                           # Variable
```

### 2. grafana-rbac-staging-secrets

**用途**: 預備環境的 API 金鑰和配置
**管道階段**: Deploy to STAGING

| 變數名稱 | 類型 | 必要性 | 描述 |
|---------|------|-------|------|
| `GRAFANA_HQ_STAG_API_KEY` | Secret | ✅ 必要 | HQ 預備環境 Grafana API 金鑰 |
| `GRAFANA_JP_STAG_API_KEY` | Secret | ✅ 必要 | Japan 預備環境 Grafana API 金鑰 |
| `TEAMS_WEBHOOK_URL` | Secret | 🔶 可選 | Teams 通知 Webhook URL |
| `NOTIFICATION_EMAIL_LIST` | Variable | 🔶 可選 | 通知郵件清單 |
| `STAGING_APPROVAL_REQUIRED` | Variable | 🔶 可選 | 是否需要額外核准 |

**範例設定**:
```yaml
GRAFANA_HQ_STAG_API_KEY: "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9..."  # Secret
GRAFANA_JP_STAG_API_KEY: "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9..."  # Secret
TEAMS_WEBHOOK_URL: "https://outlook.office.com/webhook/..."          # Secret
NOTIFICATION_EMAIL_LIST: "staging-team@company.com"                  # Variable
STAGING_APPROVAL_REQUIRED: "true"                                    # Variable
```

### 3. grafana-rbac-production-secrets

**用途**: 生產環境的 API 金鑰和配置
**管道階段**: Deploy to PRODUCTION

| 變數名稱 | 類型 | 必要性 | 描述 |
|---------|------|-------|------|
| `GRAFANA_HQ_PROD_API_KEY` | Secret | ✅ 必要 | HQ 生產環境 Grafana API 金鑰 |
| `GRAFANA_JP_PROD_API_KEY` | Secret | ✅ 必要 | Japan 生產環境 Grafana API 金鑰 |
| `TEAMS_WEBHOOK_URL` | Secret | 🔶 可選 | Teams 通知 Webhook URL |
| `SLACK_WEBHOOK_URL` | Secret | 🔶 可選 | Slack 通知 Webhook URL |
| `NOTIFICATION_EMAIL_LIST` | Variable | 🔶 可選 | 通知郵件清單 |
| `SMTP_SERVER` | Variable | 🔶 可選 | SMTP 伺服器位址 |
| `SMTP_PORT` | Variable | 🔶 可選 | SMTP 連接埠 (預設: 587) |
| `SMTP_FROM` | Variable | 🔶 可選 | 發送郵件地址 |
| `SMTP_USERNAME` | Secret | 🔶 可選 | SMTP 認證使用者名稱 |
| `SMTP_PASSWORD` | Secret | 🔶 可選 | SMTP 認證密碼 |
| `EMERGENCY_CONTACT` | Variable | 🔶 可選 | 緊急聯絡人 |

**範例設定**:
```yaml
GRAFANA_HQ_PROD_API_KEY: "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9..."  # Secret
GRAFANA_JP_PROD_API_KEY: "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9..."  # Secret
TEAMS_WEBHOOK_URL: "https://outlook.office.com/webhook/..."          # Secret
SLACK_WEBHOOK_URL: "https://hooks.slack.com/services/..."           # Secret
NOTIFICATION_EMAIL_LIST: "prod-team@company.com;sre@company.com"    # Variable
SMTP_SERVER: "smtp.company.com"                                     # Variable
SMTP_PORT: "587"                                                     # Variable
SMTP_FROM: "grafana-rbac@company.com"                               # Variable
SMTP_USERNAME: "smtp_service_account"                               # Secret
SMTP_PASSWORD: "complex_password_123!"                              # Secret
EMERGENCY_CONTACT: "oncall@company.com"                             # Variable
```

## 🛠️ 變數群組建立步驟

### 建立新變數群組

1. 前往 **Pipelines > Library**
2. 點選 **+ Variable group**
3. 填入群組資訊：
   - **Variable group name**: `grafana-rbac-{environment}-secrets`
   - **Description**: 描述此變數群組的用途
4. 點選 **+ Add** 逐一加入變數

### 加入變數的步驟

1. **Variable name**: 輸入變數名稱 (如 `GRAFANA_HQ_TEST_API_KEY`)
2. **Value**: 輸入變數值
3. **Keep this value secret**: 
   - ✅ 勾選：適用於 API 金鑰、密碼、Webhook URL
   - ❌ 不勾選：適用於一般配置參數
4. 點選 **Add variable**
5. 重複以上步驟直到所有變數加入完成
6. 點選 **Save**

### 權限設定

建立變數群組後，需要設定適當的權限：

1. 在變數群組頁面點選 **Security**
2. 設定權限：
   - **Administrators**: 專案管理員、DevOps 團隊
   - **Readers**: 開發團隊 (僅檢視權限)
   - **Users**: 管道服務帳戶

## 🔄 變數群組管理

### API 金鑰輪替程序

建議每 3-6 個月輪替一次 API 金鑰：

1. **準備階段**：
   ```bash
   # 記錄當前要輪替的環境
   ENVIRONMENTS=("hq-test" "jp-test" "hq-stag" "jp-stag" "hq-prod" "jp-prod")
   ```

2. **建立新 API 金鑰**：
   - 登入各 Grafana 實例
   - 建立新的 API 金鑰 (命名包含日期)
   - 記錄新金鑰值

3. **更新變數群組**：
   - 前往對應變數群組
   - 編輯 API 金鑰變數
   - 輸入新的金鑰值
   - 儲存變更

4. **測試驗證**：
   - 手動觸發管道測試
   - 確認新金鑰可正常使用

5. **清理舊金鑰**：
   - 在 Grafana 中刪除舊 API 金鑰
   - 更新文檔記錄

### 變數命名慣例

遵循統一的命名慣例：

```bash
# Grafana API 金鑰
GRAFANA_{REGION}_{ENVIRONMENT}_API_KEY

範例:
GRAFANA_HQ_TEST_API_KEY     # HQ 測試環境
GRAFANA_JP_PROD_API_KEY     # Japan 生產環境

# 通知相關
TEAMS_WEBHOOK_URL           # Teams 通知
SLACK_WEBHOOK_URL           # Slack 通知
NOTIFICATION_EMAIL_LIST     # Email 通知清單

# SMTP 設定
SMTP_SERVER                 # SMTP 伺服器
SMTP_USERNAME               # SMTP 使用者名稱
SMTP_PASSWORD               # SMTP 密碼
```

### 環境變數覆蓋

變數群組中的變數可以被環境變數覆蓋：

```yaml
# 管道中的使用順序
1. 環境變數 (最高優先級)
2. 變數群組變數
3. 管道變數
4. 預設值 (最低優先級)
```

## 🔍 除錯和監控

### 變數可見性檢查

檢查變數是否正確載入：

```bash
# 在管道腳本中加入除錯代碼
echo "API Key Length: ${#GRAFANA_HQ_TEST_API_KEY}"  # 顯示長度而非內容
echo "Teams webhook configured: $([ -n "$TEAMS_WEBHOOK_URL" ] && echo 'Yes' || echo 'No')"
```

### 常見問題排除

#### 1. 變數未載入
```
問題: 變數顯示為空值
原因: 變數群組未正確連結到管道階段
解決: 檢查 azure-pipelines.yml 中的變數群組引用
```

#### 2. Secret 變數在日誌中顯示
```
問題: Secret 變數值出現在管道日誌中
原因: 變數未正確標記為 Secret
解決: 重新編輯變數，確認勾選 "Keep this value secret"
```

#### 3. 權限拒絕
```
問題: 管道無法存取變數群組
原因: 管道服務帳戶缺少變數群組權限
解決: 在變數群組 Security 頁面加入管道權限
```

### 監控最佳實踐

1. **定期審計**：
   - 每季檢查變數群組權限
   - 確認不再使用的變數群組

2. **變更記錄**：
   - 文檔化所有變數變更
   - 記錄變更原因和影響範圍

3. **備份機制**：
   - 定期匯出變數群組設定
   - 建立災難復原程序

## 🔐 安全最佳實踐

### Secret 變數管理

1. **最小權限原則**：
   - 只給需要的人員存取權限
   - 定期檢查和清理權限

2. **金鑰輪替**：
   - 建立定期輪替排程
   - 自動化金鑰過期提醒

3. **存取記錄**：
   - 監控變數群組存取日誌
   - 設定異常存取告警

### 合規性要求

1. **資料分類**：
   ```
   機密等級     變數類型              範例
   極機密       生產環境 API 金鑰      GRAFANA_HQ_PROD_API_KEY
   機密         預備環境 API 金鑰      GRAFANA_HQ_STAG_API_KEY
   內部         測試環境 API 金鑰      GRAFANA_HQ_TEST_API_KEY
   公開         一般配置參數          NOTIFICATION_EMAIL_LIST
   ```

2. **審計要求**：
   - 記錄所有變數變更
   - 保留變更歷史至少 1 年
   - 定期進行安全評估

## 📋 檢查清單

### 新環境設定檢查清單

- [ ] 建立對應變數群組
- [ ] 設定所有必要變數
- [ ] 標記 Secret 變數
- [ ] 設定適當權限
- [ ] 測試變數可用性
- [ ] 更新文檔記錄

### 定期維護檢查清單

- [ ] 檢查 API 金鑰到期日
- [ ] 審查變數群組權限
- [ ] 測試通知配置
- [ ] 更新緊急聯絡資訊
- [ ] 檢查備份完整性

## 📚 相關資源

- [Azure DevOps Variable Groups 官方文檔](https://docs.microsoft.com/en-us/azure/devops/pipelines/library/variable-groups)
- [Secret Variables 最佳實踐](https://docs.microsoft.com/en-us/azure/devops/pipelines/security/secrets)
- [Grafana API Keys 管理指南](https://grafana.com/docs/grafana/latest/http_api/auth/)