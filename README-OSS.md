# 自编译说明（Android · oss 风味）

本仓库是 [chen2he/orange-cloud](https://github.com/chen2he/orange-cloud) 的 fork。Android 端自带
`oss` 产品风味：**不接 Play Billing，`isPro` 恒真，全部 Pro 功能解锁**。这是上游官方提供的
自编译解锁方式（等价于 iOS 的 `OPENSOURCE_UNLOCKED`），不需要改任何会员判断代码。

构建在 GitHub Actions 里完成，不在本地编译：

- 工作流：`.github/workflows/android-oss.yml`
- 产物：`assembleOssRelease` 生成的 APK，上传到该次运行的 **Artifacts**（`orange-cloud-oss-apk`）
- 触发：手动 `workflow_dispatch`（配好 Secrets 后手动运行）

> 许可证是 AGPL-3.0 + Commons Clause：自编译自用可以；**不要公开分发带 “Orange Cloud” 名称/图标的构建**，
> 二开分发必须换名称和图标并保留来源声明。详见上游 `LICENSE`、`TRADEMARK.md`。

## 需要配置的 Secrets

进入 fork 仓库：**Settings → Secrets and variables → Actions → Secrets → New repository secret**。

| Secret | 必填 | 说明 |
|---|---|---|
| `OAUTH_CLIENT_ID` | ✅ | 你自己创建的 Cloudflare OAuth Client ID |
| `OAUTH_REDIRECT_URI` | ✅ | 你的 Cloudflare Worker 回调地址，例如 `https://orange-cloud-oauth.<你的子域>.workers.dev/oauth/callback` |
| `ANDROID_KEYSTORE_BASE64` | 可选 | 持久签名密钥（`.jks` 的 base64）。不配则每次运行临时生成密钥签名，APK 不能覆盖升级 |
| `ANDROID_KEYSTORE_PASSWORD` | 配了密钥则必填 | keystore 密码 |
| `ANDROID_KEY_ALIAS` | 配了密钥则必填 | key alias |
| `ANDROID_KEY_PASSWORD` | 配了密钥则必填 | key 密码 |

工作流会强制检查 `OAUTH_CLIENT_ID` 和 `OAUTH_REDIRECT_URI`，缺了会直接失败并提示。

## 第一步：创建 Cloudflare OAuth Client

`oss` 风味默认不带官方 OAuth Client，也不允许用官方 `o-c.do` 中转，必须用你自己的。

### 方式 A：脚本创建（推荐，自动配齐全部 scope）

需要一个临时 Cloudflare API Token，权限为账户级 **OAuth Clients Write**，以及你的 Account ID
（Cloudflare 控制台 URL 里 `accounts/<id>` 那段）。

```bash
CLOUDFLARE_API_TOKEN=... \
CLOUDFLARE_ACCOUNT_ID=... \
OAUTH_REDIRECT_URI=https://orange-cloud-oauth.<你的子域>.workers.dev/oauth/callback \
python3 scripts/setup-cloudflare-oauth.py
```

脚本会读取 `Scopes.kt` 里 App 可能申请的全部 scope，创建私有 OAuth Client，并打印 `client_id`。
把这个 `client_id` 填到 `OAUTH_CLIENT_ID`。

### 方式 B：Cloudflare 控制台手动创建

**Manage Account → OAuth clients → Create client**：

- Grant types：勾选 `authorization_code` 和 `refresh_token`（refresh token 才能自动续期）
- Response type：`code`
- Token authentication method：`none`（PKCE 公开客户端，不需要 client secret）
- Redirect URL：填你的回调中转地址，必须和 `OAUTH_REDIRECT_URI` 完全一致
- Scopes：把 `apps/android/.../core/auth/Scopes.kt` 里的 scope 全部加入；建议在 **Choose optional scopes**
  里全部设为可选，App 的权限页才能按功能裁剪
- 保持 **Private** 即可，私有 Client 只有你自己 Cloudflare 账号的成员能授权，个人自用足够

## 第二步：部署 Cloudflare Worker 回调中转

Cloudflare OAuth 只接受 `https://` 的 redirect_uri；授权完成后需要 **302** 跳回 App 的自定义 scheme
`orangecloud://oauth/callback`。GitHub Pages 静态页无法返回 302，已关闭，改用 Worker。

仓库里的 Worker 代码：`worker/oauth-callback.js`；配置：`worker/wrangler.toml`。

### 方式 A：Cloudflare 控制台（不用装命令行）

1. 打开 **Cloudflare Dashboard → Workers & Pages → Create → Create Worker**
2. 名称填 `orange-cloud-oauth`（或你自己的名字），点 **Deploy**
3. 点 **Edit code**，把 `worker/oauth-callback.js` 的全部内容粘进去，再点 **Deploy**
4. 记下 Worker 地址，形如：
   `https://orange-cloud-oauth.<你的子域>.workers.dev`
5. 回调地址就是：
   `https://orange-cloud-oauth.<你的子域>.workers.dev/oauth/callback`

### 方式 B：Wrangler 命令行

```bash
cd worker
npx wrangler login
npx wrangler deploy
```

部署完会打印 `https://orange-cloud-oauth.<你的子域>.workers.dev`；回调地址同样是后面加 `/oauth/callback`。

### 最后一步：登记回调地址

把上面得到的回调地址填到两个地方：

1. 仓库 Secret `OAUTH_REDIRECT_URI`
2. Cloudflare OAuth Client 的 **Redirect URL**（必须逐字符一致）

Worker 只做 302 透传，不保存 code、不换 token；PKCE 和 state 校验都在 App 端完成。

## 第三步：运行构建

1. 配好上面的 Secrets
2. 打开 **Actions → Build Android OSS APK → Run workflow**
3. 运行结束后下载 Artifact `orange-cloud-oss-apk`，里面是 `orange-cloud-oss.apk` 和 sha256
4. 手机安装 APK，用 Cloudflare OAuth 登录

APK 的 applicationId 是 `jiamin.chen.orangecloud.oss`，可以和官方版共存。首次登录会请求你在 OAuth Client
里允许的权限，按需勾选即可。

## 可选：配置持久签名密钥

不配置时工作流会用临时密钥签名，APK 能装，但下次构建不能覆盖安装。想稳定升级就生成一把自己的 key：

```bash
keytool -genkeypair -v -keystore orange-cloud-oss.jks -alias orangecloud \
  -keyalg RSA -keysize 2048 -validity 10000
base64 -w0 orange-cloud-oss.jks > orange-cloud-oss.jks.b64
```

把 `.jks.b64` 的内容填到 `ANDROID_KEYSTORE_BASE64`，另外三个密码/alias 对应填好。
**不要提交 `.jks` 或 `.b64` 到仓库。**

## 常见问题

- **登录页提示“尚未配置 OAuth Client / 回调地址”**：`OAUTH_CLIENT_ID` 或 `OAUTH_REDIRECT_URI` 没注入，
  或构建时为空；重新检查 Secrets 后重跑。
- **Cloudflare 授权页报 redirect_uri 不匹配**：OAuth Client 里登记的 Redirect URL 和 Secret
  `OAUTH_REDIRECT_URI` 必须逐字符一致（包括末尾 `/`）。
- **授权页报 invalid_scope**：OAuth Client 没有允许 App 请求的 scope。用脚本创建，或手动把所有
  `Scopes.kt` 里的 scope 加进去。
- **APK 无法覆盖安装**：本次和上次使用了不同的临时签名密钥；配置持久签名 Secrets。
- **构建失败提示 JDK**：工作流已固定使用 JDK 21（`gradle-daemon-jvm.properties` 要求），不要改成 17。
