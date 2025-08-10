# Grafana RBAC Management Tool

Python 工具，用於管理 Grafana 的角色型存取控制 (RBAC)，支援 GitOps 工作流程和多環境部署。

## 特色功能

- **GitOps 工作流程**: 所有權限配置以程式碼形式管理
- **多環境支援**: 支援不同地區和環境的配置 (hq-test, jp-prod 等)
- **自動同步**: 將部門結構同步到 Grafana 組織/團隊/資料夾
- **權限映射**: 靈活的部門到產品套件權限映射
- **資料來源整合**: 從外部檔案解析組織結構
- **CLI 工具**: 完整的命令列介面進行管理

## 架構設計

```
Department (depdit) → Grafana Team → Grafana Organization (ProdSuite)
                   ↘
                    Product → Grafana Folder
```

### 資料來源

1. **cluster-info.txt**: `site|product|prodsuite` 格式
2. **orgs_employees.yaml**: 部門成員資料
3. **RBAC 映射配置**: GitOps 配置檔案

### 映射邏輯

- **ProdSuite** → Grafana Organization  
- **Team** → Grafana Team
- **Product** → Grafana Folder
- **Department** → Team membership

## 快速開始

### 1. 安裝依賴

```bash
pip install -r requirements.txt
```

### 2. 設定環境變數

```bash
cp .env.example .env
# 編輯 .env 檔案，設定 Grafana API keys
```

### 3. 準備資料檔案

建立你的資料檔案：
- `data/cluster-info.txt`
- `data/orgs_employees.yaml`

### 4. 設定 RBAC 映射

配置 prodsuite 權限檔案：

```yaml
# config/hq-test/prodsuite-a.yaml
teams:
- department-A
- department-B

# config/hq-test/prodsuite-b.yaml  
teams:
- department-C
- department-D
```

## 使用方式

### 基本命令

```bash
# 列出可用環境
python cli.py list-envs

# 驗證配置
python cli.py --env hq-test validate \
  --cluster-info test/data/cluster-info.txt \
  --orgs-employees test/data/orgs_employees.yaml

# 預覽同步 (dry-run)
python cli.py --env hq-test sync --dry-run \
  --cluster-info test/data/cluster-info.txt \
  --orgs-employees test/data/orgs_employees.yaml

# 執行同步
python cli.py --env hq-test sync \
  --cluster-info test/data/cluster-info.txt \
  --orgs-employees test/data/orgs_employees.yaml

# 查看同步狀態
python cli.py --env hq-test status \
  --cluster-info test/data/cluster-info.txt \
  --orgs-employees test/data/orgs_employees.yaml

# 比較差異
python cli.py --env hq-test diff \
  --cluster-info test/data/cluster-info.txt \
  --orgs-employees test/data/orgs_employees.yaml

# 顯示映射配置
python cli.py --env hq-test show-mappings

# 查看用戶權限
python cli.py --env hq-test user-permissions \
  --user-email john.doe@company.com \
  --cluster-info test/data/cluster-info.txt \
  --orgs-employees test/data/orgs_employees.yaml
```

### Docker 本地測試

```bash
# 啟動測試環境
docker-compose up -d

# 等待 Grafana 啟動完成
curl http://localhost:3000/api/health

# 取得 API key (登入 admin:admin123)
# 在 Grafana UI 中建立 API key 或使用預設的 admin 認證

# 設定環境變數
export GRAFANA_HQ_TEST_API_KEY=your_api_key_here

# 執行測試
python cli.py --env hq-test validate --cluster-info test/data/cluster-info.txt --orgs-employees test/data/orgs_employees.yaml
```

## 專案結構

```
grafana-rbac/
├── src/
│   ├── models.py           # 資料模型
│   ├── parsers.py          # 檔案解析器
│   ├── config_loader.py    # 配置管理
│   ├── grafana_client.py   # Grafana API 客戶端
│   └── rbac_manager.py     # 核心業務邏輯
├── config/                 # 權限配置管理
│   ├── hq-test/            # HQ 測試環境
│   │   ├── prodsuite-a.yaml
│   │   └── prodsuite-b.yaml
│   ├── hq-stag/            # HQ 預備環境
│   ├── hq-prod/            # HQ 生產環境
│   ├── jp-test/            # Japan 測試環境
│   ├── jp-stag/            # Japan 預備環境
│   └── jp-prod/            # Japan 生產環境
├── build/                  # 建置和部署配置
│   └── docker/
│       └── grafana/        # Grafana 伺服器配置
├── test/
│   ├── data/               # 測試資料
│   └── test_rbac_integration.py
├── docker-compose.yml      # Docker 測試環境
├── cli.py                  # 命令列工具
└── README.md
```

## 配置說明

### ProdSuite 配置

每個環境在 `config/{environment}/` 目錄下設定 prodsuite 權限：

```yaml
# config/hq-test/prodsuite-a.yaml
teams:
- department-A
- department-B
- department-C
```

```yaml
# config/hq-test/prodsuite-b.yaml
teams:
- department-D
- department-E
```

## 測試

```bash
# 安裝測試依賴
pip install -r requirements.txt

# 執行測試
python -m pytest test/ -v

# 執行整合測試
python test/test_rbac_integration.py
```

## 故障排除

### 常見問題

1. **API 連接失敗**
   ```
   ❌ Grafana connection failed
   ```
   - 檢查 Grafana URL 是否正確
   - 確認 API key 是否有效
   - 檢查網路連接

2. **權限不足**
   ```
   Error: 403 Forbidden
   ```
   - 確認 API key 有足夠權限 (Admin 或 Editor)
   - 檢查組織切換是否成功

3. **資料格式錯誤**
   ```
   ❌ Validation failed
   ```
   - 檢查 cluster-info.txt 格式：`site|product|prodsuite`
   - 檢查 orgs_employees.yaml 格式
   - 驗證部門映射配置

### 除錯模式

```bash
# 啟用詳細日誌
python cli.py -v --env hq-test validate

# 使用 dry-run 模式預覽變更
python cli.py --env hq-test sync --dry-run \
  --cluster-info test/data/cluster-info.txt \
  --orgs-employees test/data/orgs_employees.yaml
```

## 貢獻

歡迎提交 Issue 和 Pull Request！

## 授權

MIT License