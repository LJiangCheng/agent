# AI 编程辅助工具安装指南

> 生成时间：2026-05-16  
> 系统环境：macOS (Darwin) / Apple Silicon

---

## 一、前置依赖检查

| 依赖项 | 版本 | 状态 |
| :--- | :--- | :--- |
| Node.js | v25.9.0 | 满足 (>=20.19.0) |
| npm | 11.12.1 | 正常 |
| Python | 3.14.3 | 满足 (>=3.11) |
| pip | 26.0 | 正常 |
| Git | 2.50.1 | 正常 |
| npx | /opt/homebrew/bin/npx | 正常 |
| npm prefix | /opt/homebrew | 正常 |

---

## 二、OpenSpec 安装

### 2.1 安装命令

```bash
npm install -g @fission-ai/openspec@latest
```

### 2.2 安装输出

```
added 74 packages in 2s
25 packages are looking for funding
  run `npm fund` for details
```

### 2.3 验证结果

```bash
$ which openspec
/opt/homebrew/bin/openspec

$ openspec --version
1.3.1
```

**状态：安装成功**

---

## 三、Spec-Kit (Speckit) 安装

### 3.1 重要说明

- **正确包名**：`specify-cli`（GitHub 官方仓库）
- **错误包名**：PyPI 上的 `speckit` 是光谱学计算库，与本项目无关
- **官方仓库**：`https://github.com/github/spec-kit`
- **推荐包管理器**：`uv`（未安装）或 `pipx`（已安装）

### 3.2 安装命令（使用 pipx）

```bash
pipx install git+https://github.com/github/spec-kit.git@v0.8.11
```

### 3.3 安装输出

```
creating virtual environment...
determining package name from 'git+https://github.com/github/spec-kit.git@v0.8.11'...
creating virtual environment...
installing specify-cli from spec 'git+https://github.com/github/spec-kit.git@v0.8.11'...
done! ✨ 🌟 ✨
  installed package specify-cli 0.8.11, installed using Python 3.14.3
  These apps are now available
    - specify
```

### 3.4 验证结果

```bash
$ which specify
/Users/ljc/.local/bin/specify

$ specify --version
specify 0.8.11
```

### 3.5 快速开始

初始化项目（以 CodeBuddy 集成为例）：

```bash
specify init . --integration codebuddy
```

**状态：安装成功**

---

## 四、Superpowers 插件安装（CodeBuddy）

### 4.1 插件信息

- **名称**：Superpowers
- **版本**：5.1.0
- **来源**：GitHub `obra/superpowers`
- **功能**：为 AI 编程助手提供工程化工作流技能库（TDD、调试、协作、计划执行等）

### 4.2 安装方式

由于当前环境无 `codebuddy` CLI 命令行工具，采用**手动本地市场安装**：

1. 下载插件源码 ZIP：
   ```bash
   curl -L -o /tmp/superpowers.zip https://github.com/obra/superpowers/archive/refs/heads/main.zip
   unzip -q /tmp/superpowers.zip -d /tmp/
   ```

2. 解压源码，将skills复制到~/.codebuddy/skills目录下

### 4.3 验证方式

安装完成后，在 CodeBuddy 中输入 `/skills` 即可查看 Superpowers 提供的技能组件，包括：

- `brainstorming` — 头脑风暴
- `systematic-debugging` — 系统化调试
- `test-driven-development` — 测试驱动开发
- `writing-plans` — 编写计划
- `executing-plans` — 执行计划
- `requesting-code-review` / `receiving-code-review` — 代码审查
- `subagent-driven-development` — 子代理驱动开发
- 等 14 项核心技能

**状态：已安装到 CodeBuddy 插件目录，重启 IDE 后生效**

---

## 五、安装汇总

| 工具 | 安装路径 | 版本 | 状态 |
| :--- | :--- | :--- | :--- |
| OpenSpec | `/opt/homebrew/bin/openspec` | 1.3.1 | 可用 |
| Spec-Kit (specify) | `/Users/ljc/.local/bin/specify` | 0.8.11 | 可用 |
| Superpowers | 手动解压 | 5.1.0 | 待 IDE 刷新 |

---

## 六、常见问题

### 6.1 `npm install -g openspec` 无命令？

正确的包名带 scope：`npm install -g @fission-ai/openspec@latest`

### 6.2 `pip3 install speckit` 报错或装错包？

- PyPI 上的 `speckit` 是光谱学工具，不是 Spec-Kit
- 正确安装应使用 GitHub 源：`pipx install git+https://github.com/github/spec-kit.git@v0.8.11`
- macOS 系统 Python 为 externally-managed，推荐使用 `pipx` 或 `uv`

### 6.3 CodeBuddy 未识别 Superpowers？

由于手动安装未通过官方市场同步，建议：
1. 重启 CodeBuddy IDE
2. 或在 CodeBuddy 对话中执行：
   ```
   /plugin marketplace add obra/superpowers-marketplace
   /plugin install superpowers@superpowers-marketplace
   ```

---

## 七、参考链接

- OpenSpec: https://www.npmjs.com/package/@fission-ai/openspec
- Spec-Kit: https://github.com/github/spec-kit
- Superpowers: https://github.com/obra/superpowers
- CodeBuddy 插件文档: https://www.codebuddy.ai/docs/zh/cli/plugins
