# Grafana RBAC 部署流程指南

本文檔提供完整的 Grafana RBAC 系統部署流程說明，從初始設定到生產環境上線。

## 📋 部署概覽

### 部署架構

```
Config Changes → Git Repository → Azure Pipeline → Multi-Environment Deployment
      ↓              ↓                ↓                      ↓
   YAML Files    Version Control   CI/CD Process      TEST → STAGING → PROD
```

### 四階段部署流程

1. **Config Validation** 📋 - 配置驗證和語法檢查
2. **Deploy to TEST** 🧪 - 自動部署到測試環境
3. **Deploy to STAGING** 🎭 - 手動核准後部署到預備環境
4. **Deploy to PRODUCTION** 🚀 - 手動核准後部署到生產環境

## 🛠️ 初始部署設定

### 前置作業檢查清單

- [ ] **Azure DevOps 設定完成**
  - [ ] 專案建立完成
  - [ ] 儲存庫匯入完成
  - [ ] 變數群組設定完成
  - [ ] 環境設定完成

- [ ] **Grafana 實例準備**
  - [ ] 各環境 Grafana 實例運行正常
  - [ ] API 金鑰建立完成
  - [ ] 網路連通性確認

- [ ] **資料來源準備**
  - [ ] `test/data/cluster-info.txt` 準備完成
  - [ ] `test/data/orgs_employees.yaml` 準備完成
  - [ ] RBAC 映射配置完成

### 環境資訊確認

| 環境 | Grafana URL | 用途 | 核准要求 |
|------|-------------|------|----------|
| hq-test | http://localhost:3000 | 開發測試 | 無 |
| jp-test | https://jp-test-grafana.company.co.jp | 開發測試 | 無 |
| hq-stag | https://hq-stag-grafana.company.com | 預備環境 | ✅ 需要核准 |
| jp-stag | https://jp-stag-grafana.company.co.jp | 預備環境 | ✅ 需要核准 |
| hq-prod | https://grafana.company.com | 生產環境 | ✅ 需要核准 |
| jp-prod | https://grafana.company.co.jp | 生產環境 | ✅ 需要核准 |

## 🚀 部署流程詳解

### 階段 1: Config Validation

**目標**: 確保所有配置檔案語法正確，資料一致性良好

**執行時機**: 每次 main 分支有 config/ 或 src/ 變更時自動觸發

**執行內容**:
```bash
# 1. 檢查必要檔案存在性
✓ test/data/cluster-info.txt
✓ test/data/orgs_employees.yaml
✓ config/global/rbac_mappings.yaml

# 2. 驗證檔案格式
✓ YAML 語法檢查
✓ cluster-info.txt 格式驗證 (site|product|prodsuite)
✓ orgs_employees.yaml 結構驗證

# 3. 資料一致性檢查
✓ 部門映射完整性
✓ 產品套件一致性
✓ 成員資料格式

# 4. CLI 工具功能測試
✓ 環境配置載入測試
✓ 基本命令回應測試
```

**成功條件**: 所有驗證步驟通過
**失敗處理**: 顯示詳細錯誤訊息，阻止後續部署

### 階段 2: Deploy to TEST

**目標**: 自動部署到測試環境，驗證功能正確性

**執行時機**: Config Validation 成功後自動執行

**部署環境**: 
- `hq-test` (HQ 測試環境)
- `jp-test` (Japan 測試環境)

**執行流程**:
```mermaid
graph TD
    A[下載配置檔案] --> B[安裝 Python 依賴]
    B --> C[環境配置驗證]
    C --> D[Grafana 連通性測試]
    D --> E[執行 Dry-run 同步]
    E --> F[執行實際同步]
    F --> G[後驗證檢查]
    G --> H[生成同步報告]
```

**詳細步驟**:
1. **預同步驗證**:
   ```bash
   python cli.py --env hq-test validate --cluster-info test/data/cluster-info.txt --orgs-employees test/data/orgs_employees.yaml
   python cli.py --env jp-test validate --cluster-info test/data/cluster-info.txt --orgs-employees test/data/orgs_employees.yaml
   ```

2. **Dry-run 測試**:
   ```bash
   python cli.py --env hq-test sync --dry-run --cluster-info test/data/cluster-info.txt --orgs-employees test/data/orgs_employees.yaml
   python cli.py --env jp-test sync --dry-run --cluster-info test/data/cluster-info.txt --orgs-employees test/data/orgs_employees.yaml
   ```

3. **實際同步**:
   ```bash
   python cli.py --env hq-test sync --cluster-info test/data/cluster-info.txt --orgs-employees test/data/orgs_employees.yaml
   python cli.py --env jp-test sync --cluster-info test/data/cluster-info.txt --orgs-employees test/data/orgs_employees.yaml
   ```

4. **後驗證**:
   ```bash
   python cli.py --env hq-test status --cluster-info test/data/cluster-info.txt --orgs-employees test/data/orgs_employees.yaml
   python cli.py --env jp-test status --cluster-info test/data/cluster-info.txt --orgs-employees test/data/orgs_employees.yaml
   ```

**成功條件**: 兩個測試環境同步成功
**失敗處理**: 停止管道執行，發送失敗通知

### 階段 3: Deploy to STAGING

**目標**: 部署到預備環境，進行生產前最後驗證

**執行時機**: Deploy to TEST 成功後，需要**手動核准**

**部署環境**: 
- `hq-stag` (HQ 預備環境)
- `jp-stag` (Japan 預備環境)

**核准流程**:
1. **自動通知**: 系統發送核准請求到指定人員
2. **核准等待**: 最多等待 24 小時
3. **核准確認**: 核准者檢查測試結果後核准
4. **執行部署**: 核准後自動開始部署

**執行內容**: 與 TEST 環境相同的流程，但針對 STAGING 環境

**驗證重點**:
- 生產級資料量測試
- 效能基準測試
- 安全性檢查
- 備份和復原測試

### 階段 4: Deploy to PRODUCTION

**目標**: 部署到生產環境，實現業務價值

**執行時機**: Deploy to STAGING 成功後，需要**手動核准**

**部署環境**: 
- `hq-prod` (HQ 生產環境)  
- `jp-prod` (Japan 生產環境)

**核准流程**:
1. **多重核准**: 需要至少 2 人核准
2. **核准等待**: 最多等待 48 小時
3. **變更窗口**: 僅在指定維護窗口執行
4. **執行部署**: 所有條件滿足後開始部署

**額外安全措施**:
- **藍綠部署**: 保留舊配置以供緊急回滾
- **分階段部署**: 先部署 HQ，成功後再部署 Japan
- **實時監控**: 部署過程中持續監控系統健康狀況
- **自動回滾**: 檢測到異常時自動觸發回滾

### 階段 5: Post Deployment

**目標**: 發送部署結果通知，記錄部署歷史

**執行時機**: 所有部署階段完成後 (無論成功或失敗)

**通知渠道**:
- 📧 **Email**: 發送詳細的部署報告
- 💬 **Teams**: 發送狀態摘要
- 📱 **Slack**: 生產環境通知 (僅生產部署)

## 📋 操作手冊

### 日常部署操作

#### 1. 配置變更流程

```bash
# 1. 建立功能分支
git checkout -b feature/add-new-department

# 2. 修改配置檔案
# 編輯 config/global/rbac_mappings.yaml
# 編輯 test/data/orgs_employees.yaml

# 3. 本地測試
python cli.py --env hq-test validate --cluster-info test/data/cluster-info.txt --orgs-employees test/data/orgs_employees.yaml

# 4. 提交變更
git add .
git commit -m "feat: add marketing department RBAC configuration"

# 5. 建立 Pull Request
git push origin feature/add-new-department
```

#### 2. 緊急修復流程

```bash
# 1. 建立熱修復分支
git checkout -b hotfix/fix-critical-rbac-issue

# 2. 進行必要修改
# 修復配置問題

# 3. 快速驗證
python cli.py --env hq-test validate

# 4. 直接合併到 main (跳過 PR 流程)
git checkout main
git merge hotfix/fix-critical-rbac-issue
git push origin main

# 5. 監控部署進度
# 前往 Azure DevOps 監控管道執行
```

#### 3. 回滾操作流程

```bash
# 方法 1: Git 回滾 (推薦)
git revert <commit-hash>
git push origin main

# 方法 2: 手動修復
# 編輯配置檔案回到上一個已知良好狀態
# 提交修復變更

# 方法 3: 緊急停用 (極端情況)
# 在各環境手動停用有問題的配置
# 之後再透過 GitOps 流程修復
```

### 監控和維護

#### 健康檢查

定期執行健康檢查：

```bash
# 本地健康檢查
./.azure/pipelines/scripts/health-check.sh --check-all --verbose

# 特定環境檢查
./.azure/pipelines/scripts/health-check.sh hq-prod --json

# Azure Pipeline 中的健康檢查
# 查看管道執行歷史中的健康檢查報告
```

#### 效能監控

監控關鍵指標：

- **部署時間**: 正常情況下 < 10 分鐘
- **成功率**: 目標 > 95%
- **MTTR**: 平均修復時間 < 2 小時
- **MTBF**: 平均故障間隔 > 30 天

#### 定期維護任務

**每週**:
- [ ] 檢查管道執行狀況
- [ ] 檢查通知配置
- [ ] 檢視錯誤日誌

**每月**:
- [ ] API 金鑰到期檢查
- [ ] 權限審計
- [ ] 效能報告檢視
- [ ] 備份完整性檢查

**每季**:
- [ ] API 金鑰輪替
- [ ] 災難復原演練
- [ ] 安全評估
- [ ] 文檔更新

## 🚨 故障排除

### 常見問題和解決方案

#### 1. 配置驗證失敗

**症狀**: Config Validation 階段失敗
**原因**: YAML 語法錯誤或資料不一致
**解決步驟**:
```bash
# 1. 本地驗證
python cli.py --env hq-test validate --cluster-info test/data/cluster-info.txt --orgs-employees test/data/orgs_employees.yaml

# 2. 檢查具體錯誤
./.azure/pipelines/scripts/validate-config.sh --verbose

# 3. 修復問題後重新提交
```

#### 2. Grafana 連接失敗

**症狀**: 無法連接到 Grafana 實例
**原因**: API 金鑰過期、網路問題、URL 錯誤
**解決步驟**:
```bash
# 1. 檢查 API 金鑰
curl -H "Authorization: Bearer $GRAFANA_HQ_TEST_API_KEY" \
     https://grafana-url/api/health

# 2. 檢查網路連通性
ping grafana-hostname
nslookup grafana-hostname

# 3. 更新 API 金鑰 (如已過期)
# 前往 Azure DevOps 變數群組更新
```

#### 3. 同步部分失敗

**症狀**: 某些組織或團隊同步失敗
**原因**: 權限不足、資源衝突、網路間歇性問題
**解決步驟**:
```bash
# 1. 檢查詳細狀態
python cli.py --env hq-prod status --cluster-info test/data/cluster-info.txt --orgs-employees test/data/orgs_employees.yaml

# 2. 檢查差異
python cli.py --env hq-prod diff --cluster-info test/data/cluster-info.txt --orgs-employees test/data/orgs_employees.yaml

# 3. 重新同步
python cli.py --env hq-prod sync --cluster-info test/data/cluster-info.txt --orgs-employees test/data/orgs_employees.yaml
```

### 緊急聯絡資訊

| 角色 | 聯絡方式 | 責任範圍 |
|------|----------|----------|
| 系統管理員 | admin@company.com | 系統整體維護 |
| DevOps 團隊 | devops@company.com | 管道和部署問題 |
| Grafana 管理員 | grafana-admin@company.com | Grafana 相關問題 |
| 業務聯絡人 | business@company.com | 業務影響評估 |

## 📊 成功指標

### 部署品質指標

- **部署成功率**: > 95%
- **部署時間**: < 15 分鐘 (完整流程)
- **回滾時間**: < 5 分鐘
- **配置漂移檢測時間**: < 1 小時

### 業務影響指標

- **權限設定準確率**: > 99%
- **用戶訪問中斷時間**: < 1 分鐘
- **合規性**: 100% (無權限洩露事件)
- **審計通過率**: 100%

## 📚 相關文檔

- [Azure DevOps 設定指南](azure-devops-setup.md)
- [變數群組管理指南](variable-groups.md)
- [系統需求規格](../REQUIREMENTS.md)
- [使用說明](../README.md)