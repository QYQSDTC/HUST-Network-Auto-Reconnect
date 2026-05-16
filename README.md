# 华科校园网自动重连

Fork 自 [auto-connect-school-network](https://github.com/Kingdo777/auto-connect-school-network)，修复了「认证设备响应超时」等问题，并支持配置抽离 + launchd 持续监控。

## 特性

- 凭证 / 抓包数据全部放在 `config.json`，主程序不存敏感信息
- 失败指数退避（默认 10s → 600s 封顶），避免一直高频刷登录接口
- `logging` 输出带时间戳，便于 launchd 日志查看
- 跨平台 ping，支持 macOS / Linux / Windows

## 抓包

每台设备各自抓一次包，**不要共用**（headers / data 里含 `mac`、`wlanuserip`、`JSESSIONID` 等设备绑定字段）。

1. 进入校园网登录界面
2. 按 F12 打开控制台，在网络面板里勾选「保留日志」

![校园网登陆界面](./img/CleanShot-3QDdfA9k@2x.png)

3. 点击登录，然后查看 `InterFace.do?method=login` 对应的 headers 和 data

![控制台](./img/CleanShot-LOEqLuGy@2x.png)

![InterFace](./img/CleanShot-y9YxTDpp@2x.png)

## 配置

复制模板并填入抓包得到的内容：

```bash
cp config.example.json config.json
```

需要替换的字段：

- `headers.Cookie` — 整段 Cookie
- `headers.Referer` — 完整 Referer URL
- `data.userId` — 学号
- `data.password` — 抓包得到的加密 password
- `data.queryString` — 完整 queryString

## 本地运行

```bash
pip install -r requirements.txt
python3 main.py
```

## 通过 launchd 后台常驻 (macOS)

> 强烈建议把脚本放在**本地路径**（如 `~/Scripts/hust-net/`），而不是 iCloud Drive。
> iCloud 的「优化储存」可能会把文件 evict 到云端，导致 launchd 启动时找不到文件。
> 多设备各自维护一份本地副本，配合各自抓包的 `config.json` 使用，互不冲突。

1. 部署到本地：

   ```bash
   mkdir -p ~/Scripts/hust-net
   cp main.py config.example.json requirements.txt ~/Scripts/hust-net/
   cd ~/Scripts/hust-net
   cp config.example.json config.json   # 然后填入本机抓包数据
   ```

2. 安装依赖（建议系统 Python 或独立 venv）：

   ```bash
   python3 -m pip install --user -r requirements.txt
   ```

3. 创建 LaunchAgent：把仓库里的 `com.qyq.hust-net.plist` 拷到 `~/Library/LaunchAgents/`，按需修改路径。

4. 加载并启动：

   ```bash
   launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.qyq.hust-net.plist
   launchctl enable gui/$(id -u)/com.qyq.hust-net
   launchctl kickstart -k gui/$(id -u)/com.qyq.hust-net
   ```

5. 查看日志：

   ```bash
   tail -f ~/Scripts/hust-net/stdout.log
   tail -f ~/Scripts/hust-net/stderr.log
   ```

6. 停止 / 卸载：

   ```bash
   launchctl bootout gui/$(id -u)/com.qyq.hust-net
   ```

## 多设备说明

两台 Mac 同账号同时跑**不冲突**（华科允许同账号多设备在线），但：

- 必须**各自抓包**配置 `config.json`（mac/wlanuserip/Cookie 都是设备相关的）
- 脚本和日志放本地，避免 iCloud 同步出冲突副本
- iCloud 上的这份当作「模板/版本控制」用，敏感的 `config.json` 已被 `.gitignore` 排除
