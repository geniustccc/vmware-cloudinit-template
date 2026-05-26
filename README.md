# vSphere Cloud-Init 虚拟机克隆工具

一套用于 vSphere 环境的虚拟机自动化工具集，支持通过 Cloud-Init 实现虚拟机克隆和自动初始化配置。

## 📖 使用说明

> 💡 **具体使用说明详见**: [VMware Cloud-Init 模板制作与使用指南](https://geniustccc.cn/article/devops/vmware/vmware-cloudinit-template.html)

## 📋 功能特性

- ✅ **查看模板列表** - 获取 vCenter 中所有虚拟机模板
- ✅ **克隆虚拟机** - 从模板克隆新虚拟机并自动注入 Cloud-Init 配置
- ✅ **Cloud-Init 集成** - 支持 metadata 和 userdata 配置，实现自动化初始化
- ✅ **配置验证** - 检查虚拟机的 guestinfo 配置是否正确注入
- ✅ **多环境支持** - 支持 vCenter 和 ESXi 直连两种模式

## 📁 项目结构

```
vsphere_cloud-init_test/
├── clone_vm_cloudinit.py      # 克隆虚拟机并注入 Cloud-Init 配置
├── get_vm_templates.py        # 获取 vCenter 中的所有虚拟机模板
├── check_vm_extra_config.py   # 检查虚拟机的 guestinfo 配置
├── requirements.txt           # Python 依赖
├── .gitignore                 # Git 忽略规则
├── test/                      # 测试配置文件目录
│   ├── config.example.yaml    # 配置文件模板（需复制为 config.yaml）
│   ├── config.yaml            # 实际配置文件（不被 git 跟踪）
│   ├── metadata.yaml          # Cloud-Init metadata 配置
│   └── userdata.yaml          # Cloud-Init userdata 配置
└── venv/                      # Python 虚拟环境
```

## 🚀 快速开始

### 1. 环境要求

- Python 3.8+
- vCenter Server 7.0+ 或 ESXi 7.0+
- 已配置 Cloud-Init 数据源的虚拟机模板（支持 VMware 数据源）

### 2. 安装依赖

```bash
# 创建虚拟环境
python3 -m venv venv

# 激活虚拟环境
source venv/bin/activate

# 安装依赖
pip install -r requirements.txt
```

### 3. 配置连接信息

```bash
# 复制配置模板
cp test/config.example.yaml test/config.yaml

# 编辑配置文件，填入你的 vCenter 连接信息
vim test/config.yaml
```

配置文件格式：

```yaml
vcenter:
  host: "your_vcenter_host"
  port: 443
  username: "your_username"
  password: "your_password"
```



### 1. 查看可用模板

列出 vCenter 中所有的虚拟机模板：

```bash
python3 get_vm_templates.py
```

输出示例：
```
正在连接到 vCenter: 192.168.11.100...
✓ 连接成功！

正在获取虚拟机模板...

共找到 3 个虚拟机模板:

序号   模板名称                                   数据中心             路径
----------------------------------------------------------------------------------------------------
1      ubuntu-22.04-cloudinit-template            Datacenter1          /Templates
2      ubuntu-20.04-template                      Datacenter1          /Templates
3      centos-8-cloudinit                         Datacenter2          /VMs/Templates
```

### 2. 配置 Cloud-Init

编辑 `test/metadata.yaml` 和 `test/userdata.yaml`：

**metadata.yaml** - 网络配置和实例信息：

```yaml
instance-id: "cloudinit-test"
local-hostname: "myvm"
cloud-name: "vSphere"
network:
  version: 2
  ethernets:
    ens160:
      match:
        name: ens*
      addresses:
        - 192.168.10.200/24
      gateway4: 192.168.10.1
      nameservers:
        addresses:
          - 223.5.5.5
```

**userdata.yaml** - 系统初始化配置：

```yaml
#cloud-config
hostname: myvm
manage_etc_hosts: true
package_update: true
packages:
  - curl
  - vim
  - net-tools
runcmd:
  - [ systemctl, restart, ssh ]
  - [ echo, "Cloud-init finished at $(date)", ">>", "/var/log/cloud-init-done.log" ]
```

### 3. 克隆虚拟机

**基本用法**（使用默认配置）：

```bash
python3 clone_vm_cloudinit.py --template ubuntu-22.04-cloudinit-template --name my-new-vm
```

**高级用法**（指定各项参数）：

```bash
python3 clone_vm_cloudinit.py \
  --template ubuntu-22.04-cloudinit-template \
  --name my-new-vm \
  --metadata test/metadata.yaml \
  --userdata test/userdata.yaml \
  --datacenter Datacenter1 \
  --datastore datastore1 \
  --resourcepool Resources
```

**ESXi 直连模式**：

```bash
python3 clone_vm_cloudinit.py \
  --template ubuntu-22.04-cloudinit-template \
  --name my-new-vm \
  --esxi-host 192.168.11.50
```

**参数说明**：

| 参数 | 简写 | 必需 | 说明 |
|------|------|------|------|
| `--template` | `-t` | ✅ | 模板名称 |
| `--name` | `-n` | ✅ | 新虚拟机名称 |
| `--metadata` | `-m` | ❌ | metadata.yaml 路径（默认: test/metadata.yaml） |
| `--userdata` | `-u` | ❌ | userdata.yaml 路径（默认: test/userdata.yaml） |
| `--datacenter` | `-dc` | ❌ | 数据中心名称 |
| `--datastore` | `-ds` | ❌ | 数据存储名称 |
| `--resource-pool` | `-rp` | ❌ | 资源池名称（vCenter 环境） |
| `--esxi-host` | `-eh` | ❌ | ESXi 主机名称或 IP |
| `--config` | `-c` | ❌ | 配置文件路径（默认: test/config.yaml） |

### 4. 验证 Cloud-Init 配置

克隆完成后，检查 guestinfo 配置是否正确注入：

```bash
python3 check_vm_extra_config.py --vm-name my-new-vm
```

输出示例：
```
虚拟机信息:
  名称: my-new-vm
  状态: poweredOn
  MOID: vm-1234

所有 guestinfo.* 属性:
--------------------------------------------------------------------------------
  guestinfo.metadata: 256 字节
  guestinfo.metadata.encoding: 6 字节
  guestinfo.userdata: 512 字节
  guestinfo.userdata.encoding: 6 字节
```

### 5. 验证 Cloud-Init 执行结果

SSH 登录到新克隆的虚拟机，检查 Cloud-Init 执行情况：

```bash
# 检查主机名
hostname

# 检查网络配置
ip addr

# 查看 Cloud-Init 日志
cat /var/log/cloud-init.log
cat /var/log/cloud-init-output.log

# 检查自定义命令是否执行
cat /var/log/cloud-init-done.log
```

## 🔧 工作原理

### Cloud-Init 注入流程

1. **克隆虚拟机** - 从模板克隆新 VM（不立即开机）
2. **Base64 编码** - 将 metadata 和 userdata 进行 base64 编码
3. **注入 guestinfo** - 通过 `ReconfigVM_Task` 设置 extraConfig：
   - `guestinfo.metadata` - Cloud-Init metadata（base64）
   - `guestinfo.metadata.encoding` - "base64"
   - `guestinfo.userdata` - Cloud-Init userdata（base64）
   - `guestinfo.userdata.encoding` - "base64"
4. **启动虚拟机** - Cloud-Init 在首次启动时读取 guestinfo 并自动配置

### 技术要点

- 使用 VMware Cloud-Init 数据源（需要模板内安装 cloud-init）
- metadata 和 userdata 需要 base64 编码后注入
- 必须在虚拟机开机前完成 guestinfo 配置
- 支持 Ubuntu、CentOS 等主流 Linux 发行版

## ⚠️ 注意事项

1. **模板要求**
   - 模板必须已安装 cloud-init（版本支持 VMware 数据源）
   - 建议模板中启用 cloud-init 日志以便调试

2. **网络配置**
   - 确保 metadata.yaml 中的网络配置与实际环境匹配
   - IP 地址不能与现有虚拟机冲突

3. **安全提醒**
   - `config.yaml` 包含敏感信息，已被 `.gitignore` 忽略
   - 不要将 `config.yaml` 提交到版本控制系统
   - 使用 `config.example.yaml` 作为模板共享给团队

4. **权限要求**
   - vCenter 用户需要有虚拟机克隆、配置修改权限
   - 确保对目标 datastore 有写入权限

## 🐛 故障排查

### 问题：克隆失败

**可能原因**：
- 模板名称错误
- 资源池或 datastore 不存在
- 权限不足

**解决方法**：
```bash
# 先查看可用模板
python3 get_vm_templates.py

# 检查错误信息中的具体原因
```

### 问题：Cloud-Init 未执行

**可能原因**：
- 模板未安装 cloud-init
- guestinfo 未正确注入
- cloud-init 配置错误

**解决方法**：
```bash
# 检查 guestinfo 配置
python3 check_vm_extra_config.py --vm-name my-new-vm

# SSH 登录虚拟机检查日志
ssh user@192.168.10.200
cat /var/log/cloud-init.log
cloud-init status
```

### 问题：网络配置不生效

**可能原因**：
- 网卡名称不匹配（metadata.yaml 中的 ens160 与实际不符）
- IP 地址冲突

**解决方法**：
```bash
# 检查虚拟机实际网卡名称
ip link show

# 修改 metadata.yaml 中的网卡名称
# 然后重新克隆
```

## 📝 许可证

本项目仅供学习和测试使用。

## 🤝 贡献

欢迎提交 Issue 和 Pull Request！

## 📧 联系方式

如有问题，请提交 Issue 或联系项目维护者。
