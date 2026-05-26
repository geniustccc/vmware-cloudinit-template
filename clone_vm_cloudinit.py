#!/usr/bin/env python3
"""
vSphere Cloud-Init 虚拟机克隆脚本
从 VM 模板克隆虚拟机，并使用 Cloud-Init metadata 和 userdata 进行初始化
"""

from pyVim.connect import SmartConnect, Disconnect
from pyVmomi import vim
import ssl
import yaml
import os
import time
import argparse
import base64


def load_config(config_path=None):
    """从 YAML 配置文件加载 vCenter 连接信息"""
    if config_path is None:
        config_path = os.path.join(os.path.dirname(__file__), 'test', 'config.yaml')
    
    if not os.path.exists(config_path):
        raise FileNotFoundError(f"配置文件不存在: {config_path}")
    
    with open(config_path, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)
    
    return config['vcenter']


def load_yaml_file(file_path):
    """加载 YAML 文件内容"""
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"文件不存在: {file_path}")
    
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    return content


def get_obj(content, vimtype, name):
    """获取指定类型的对象"""
    obj = None
    container = content.viewManager.CreateContainerView(
        content.rootFolder, vimtype, True
    )
    for item in container.view:
        if item.name == name:
            obj = item
            break
    container.Destroy()
    return obj


def get_datastore(content, name, datacenter=None):
    """获取数据存储"""
    if datacenter:
        folder = datacenter.datastoreFolder
    else:
        folder = content.rootFolder
    
    return get_obj(content, [vim.Datastore], name)


def get_resource_pool(content, name, datacenter=None):
    """获取资源池"""
    if datacenter:
        folder = datacenter.hostFolder
    else:
        folder = content.rootFolder
    
    return get_obj(content, [vim.ResourcePool], name)


def get_esxi_host(content, name, datacenter=None):
    """获取 ESXi 主机对象"""
    if datacenter:
        folder = datacenter.hostFolder
    else:
        folder = content.rootFolder
    
    return get_obj(content, [vim.HostSystem], name)


def clone_vm_with_cloudinit(
    si, template_name, vm_name, metadata_path, userdata_path,
    datacenter_name=None, datastore_name=None, resource_pool_name=None, esxi_host_name=None
):
    """
    使用 Cloud-Init 克隆虚拟机
    
    参数:
        si: ServiceInstance 对象
        template_name: 模板名称
        vm_name: 新虚拟机名称
        metadata_path: metadata.yaml 文件路径
        userdata_path: userdata.yaml 文件路径
        datacenter_name: 数据中心名称（可选）
        datastore_name: 数据存储名称（可选）
        resource_pool_name: 资源池名称（可选，用于 vCenter）
        esxi_host_name: ESXi 主机名称（可选，用于直接连接 ESXi）
    """
    content = si.RetrieveContent()
    
    # 获取模板
    print(f"正在查找模板: {template_name}...")
    template = get_obj(content, [vim.VirtualMachine], template_name)
    if not template:
        raise ValueError(f"未找到模板: {template_name}")
    
    if not template.config.template:
        raise ValueError(f"虚拟机 {template_name} 不是模板")
    
    print(f"✓ 找到模板: {template_name}")
    
    # 加载 metadata 和 userdata
    print(f"\n正在加载 Cloud-Init 配置文件...")
    metadata_text = load_yaml_file(metadata_path)
    # 移除末尾的换行符（按照 vSphere API 要求）
    metadata_text = metadata_text.rstrip('\n')
    print(f"✓ 已加载 metadata: {metadata_path}")
    
    userdata_text = load_yaml_file(userdata_path)
    # 移除末尾的换行符（按照 vSphere API 要求）
    userdata_text = userdata_text.rstrip('\n')
    print(f"✓ 已加载 userdata: {userdata_path}")
    
    # 获取数据中心（如果指定）
    datacenter = None
    if datacenter_name:
        datacenter = get_obj(content, [vim.Datacenter], datacenter_name)
        if not datacenter:
            raise ValueError(f"未找到数据中心: {datacenter_name}")
    
    # 获取数据存储（如果指定）
    datastore = None
    if datastore_name:
        datastore = get_datastore(content, datastore_name, datacenter)
        if not datastore:
            raise ValueError(f"未找到数据存储: {datastore_name}")
    
    # 获取资源池（如果指定，用于 vCenter 环境）
    resource_pool = None
    if resource_pool_name:
        resource_pool = get_resource_pool(content, resource_pool_name, datacenter)
        if not resource_pool:
            raise ValueError(f"未找到资源池: {resource_pool_name}")
    
    # 获取 ESXi 主机（如果指定，用于 ESXi 直连环境）
    esxi_host = None
    if esxi_host_name:
        esxi_host = get_esxi_host(content, esxi_host_name, datacenter)
        if not esxi_host:
            raise ValueError(f"未找到 ESXi 主机: {esxi_host_name}")
        print(f"✓ 找到 ESXi 主机: {esxi_host_name}")
    
    # 创建 CustomizationSpec
    print(f"\n正在创建 CustomizationSpec...")
    
    # 创建 CloudinitPrep 对象
    cloudinit = vim.vm.customization.CloudinitPrep()
    cloudinit.metadata = metadata_text
    cloudinit.userdata = userdata_text
    
    # 创建 GlobalIPSettings（必须存在，但可以为空）
    ip_settings = vim.vm.customization.GlobalIPSettings()
    
    # 创建 CustomizationSpec
    cust_spec = vim.vm.customization.Specification()
    cust_spec.identity = cloudinit
    cust_spec.globalIPSettings = ip_settings
    
    print(f"✓ CustomizationSpec 创建完成")
    
    # 设置克隆位置
    if datacenter:
        vm_folder = datacenter.vmFolder
    else:
        vm_folder = content.rootFolder
    
    # 创建克隆规格
    clone_spec = vim.vm.CloneSpec()
    clone_spec.customization = None  # 不使用 CustomizeVM_Task（因为它不会写入 guestinfo）
    clone_spec.powerOn = False  # 克隆后不要开机，先通过 ReconfigVM_Task 设置 guestinfo
    clone_spec.template = False
    
    # 设置存储位置和计算资源
    if datastore or esxi_host:
        relocate_spec = vim.vm.RelocateSpec()
        
        if datastore:
            relocate_spec.datastore = datastore
        
        # 优先使用 ESXi 主机（ESXi 直连模式）
        if esxi_host:
            # ESXi 环境下，使用主机的默认资源池
            relocate_spec.host = esxi_host
            # 在 ESXi 上，资源池是主机本身
            if not resource_pool:
                resource_pool = esxi_host.parent.resourcePool
                print(f"  使用 ESXi 主机的默认资源池")
        
        if resource_pool:
            relocate_spec.pool = resource_pool
        
        clone_spec.location = relocate_spec
    
    # 执行克隆任务
    print(f"\n开始克隆虚拟机: {vm_name}...")
    print(f"  Cloud-Init 配置将随克隆一起应用")
    clone_task = template.CloneVM_Task(
        folder=vm_folder,
        name=vm_name,
        spec=clone_spec
    )
    
    # 等待克隆完成
    print("等待克隆任务完成...")
    while clone_task.info.state in [vim.TaskInfo.State.running, vim.TaskInfo.State.queued]:
        time.sleep(2)
        print(f"  任务状态: {clone_task.info.state}")
    
    # 检查克隆结果
    if clone_task.info.state != vim.TaskInfo.State.success:
        print(f"\n✗ 克隆失败: {clone_task.info.error}")
        return False
    
    print(f"\n✓ 虚拟机克隆成功: {vm_name}")
    
    # 获取新克隆的虚拟机
    new_vm = get_obj(content, [vim.VirtualMachine], vm_name)
    if not new_vm:
        print(f"\n✗ 无法找到新克隆的虚拟机: {vm_name}")
        return False
    
    # 等待虚拟机状态稳定
    print(f"\n等待虚拟机状态稳定...")
    time.sleep(5)
    
    # 通过 ReconfigVM_Task 直接设置 guestinfo（这是真正有效的方法）
    print(f"\n正在设置 guestinfo (通过 ReconfigVM_Task)...")
    print(f"  Metadata 长度: {len(metadata_text)} 字节")
    print(f"  Userdata 长度: {len(userdata_text)} 字节")
    
    # 对 metadata 和 userdata 进行 base64 编码
    metadata_b64 = base64.b64encode(metadata_text.encode('utf-8')).decode('utf-8')
    userdata_b64 = base64.b64encode(userdata_text.encode('utf-8')).decode('utf-8')
    
    print(f"  Metadata (base64): {len(metadata_b64)} 字节")
    print(f"  Userdata (base64): {len(userdata_b64)} 字节")
    
    # 创建 extraConfig 配置项
    config_spec = vim.vm.ConfigSpec()
    config_spec.extraConfig = [
        vim.OptionValue(key='guestinfo.metadata', value=metadata_b64),
        vim.OptionValue(key='guestinfo.metadata.encoding', value='base64'),
        vim.OptionValue(key='guestinfo.userdata', value=userdata_b64),
        vim.OptionValue(key='guestinfo.userdata.encoding', value='base64')
    ]
    
    # 应用配置
    print(f"  正在应用 extraConfig...")
    config_task = new_vm.ReconfigVM_Task(config_spec)
    
    # 等待配置任务完成
    while config_task.info.state in [vim.TaskInfo.State.running, vim.TaskInfo.State.queued]:
        time.sleep(2)
        print(f"    配置任务状态: {config_task.info.state}")
    
    if config_task.info.state == vim.TaskInfo.State.success:
        print(f"✓ guestinfo 配置成功")
        
        # 刷新虚拟机对象并验证配置
        print(f"\n验证 guestinfo 配置...")
        time.sleep(2)  # 等待配置生效
        new_vm = get_obj(content, [vim.VirtualMachine], vm_name)  # 重新获取虚拟机对象
        
        if hasattr(new_vm.config, 'extraConfig') and new_vm.config.extraConfig:
            for option in new_vm.config.extraConfig:
                if option.key.startswith('guestinfo.'):
                    print(f"\n{'='*80}")
                    print(f"  配置项: {option.key}")
                    print(f"  长度: {len(option.value)} 字节")
                    print(f"  内容:")
                    print(f"{'-'*80}")
                    # 如果是 base64 编码的内容，尝试解码显示
                    if option.key in ['guestinfo.metadata', 'guestinfo.userdata']:
                        try:
                            decoded = base64.b64decode(option.value).decode('utf-8')
                            print(decoded)
                        except Exception as e:
                            print(option.value)
                    else:
                        print(option.value)
                    print(f"{'='*80}")
        else:
            print(f"  ⚠ 警告: 无法验证 guestinfo 配置")
    elif config_task.info.state == vim.TaskInfo.State.error:
        print(f"✗ guestinfo 配置失败: {config_task.info.error}")
        return False
    else:
        print(f"\n? 未知状态: {config_task.info.state}")
        return False
    
    # 启动虚拟机
    print(f"\n正在启动虚拟机...")
    power_on_task = new_vm.PowerOnVM_Task()
    
    while power_on_task.info.state in [vim.TaskInfo.State.running, vim.TaskInfo.State.queued]:
        time.sleep(2)
        print(f"  开机任务状态: {power_on_task.info.state}")
    
    if power_on_task.info.state == vim.TaskInfo.State.success:
        print(f"\n✓ 虚拟机已启动: {vm_name}")
        print(f"  Cloud-Init 将在启动时自动应用配置...")
        return True
    elif power_on_task.info.state == vim.TaskInfo.State.error:
        print(f"\n✗ 虚拟机启动失败: {power_on_task.info.error}")
        return False
    else:
        print(f"\n? 未知状态: {power_on_task.info.state}")
        return False


def main():
    parser = argparse.ArgumentParser(
        description='使用 Cloud-Init 从模板克隆 vSphere 虚拟机'
    )
    parser.add_argument(
        '--template', '-t',
        required=True,
        help='模板名称'
    )
    parser.add_argument(
        '--name', '-n',
        required=True,
        help='新虚拟机名称'
    )
    parser.add_argument(
        '--metadata', '-m',
        default=None,
        help='metadata.yaml 文件路径（默认: test/metadata.yaml）'
    )
    parser.add_argument(
        '--userdata', '-u',
        default=None,
        help='userdata.yaml 文件路径（默认: test/userdata.yaml）'
    )
    parser.add_argument(
        '--datacenter', '-dc',
        default=None,
        help='数据中心名称（可选）'
    )
    parser.add_argument(
        '--datastore', '-ds',
        default=None,
        help='数据存储名称（可选）'
    )
    parser.add_argument(
        '--resource-pool', '-rp',
        default=None,
        help='资源池名称（可选，用于 vCenter 环境）'
    )
    parser.add_argument(
        '--esxi-host', '-eh',
        default=None,
        help='ESXi 主机名称或 IP（可选，用于直接指定 ESXi 主机）'
    )
    parser.add_argument(
        '--config', '-c',
        default=None,
        help='配置文件路径（默认: test/config.yaml）'
    )
    
    args = parser.parse_args()
    
    # 设置默认文件路径
    if args.metadata is None:
        args.metadata = os.path.join(os.path.dirname(__file__), 'test', 'metadata.yaml')
    if args.userdata is None:
        args.userdata = os.path.join(os.path.dirname(__file__), 'test', 'userdata.yaml')
    
    # 加载配置
    try:
        config = load_config(args.config)
    except Exception as e:
        print(f"错误: 无法加载配置文件 - {str(e)}")
        return
    
    # 连接 vCenter
    context = ssl._create_unverified_context()
    
    try:
        print(f"正在连接到 vCenter: {config['host']}...")
        si = SmartConnect(
            host=config['host'],
            user=config['username'],
            pwd=config['password'],
            port=config.get('port', 443),
            sslContext=context
        )
        print(f"✓ 连接成功！\n")
        
        # 执行克隆
        success = clone_vm_with_cloudinit(
            si=si,
            template_name=args.template,
            vm_name=args.name,
            metadata_path=args.metadata,
            userdata_path=args.userdata,
            datacenter_name=args.datacenter,
            datastore_name=args.datastore,
            resource_pool_name=args.resource_pool,
            esxi_host_name=args.esxi_host
        )
        
        # 断开连接
        Disconnect(si)
        print("\n已断开连接。")
        
        if success:
            print("\n🎉 克隆任务完成！")
            print(f"请等待虚拟机启动后，通过以下方式验证 Cloud-Init：")
            print(f"  1. SSH 登录虚拟机")
            print(f"  2. 检查主机名: hostname")
            print(f"  3. 检查网络配置: ip addr")
            print(f"  4. 检查 Cloud-Init 日志: cat /var/log/cloud-init.log")
        else:
            print("\n❌ 克隆任务失败，请检查上面的错误信息。")
        
    except Exception as e:
        print(f"\n错误: {str(e)}")
        import traceback
        traceback.print_exc()


if __name__ == '__main__':
    main()
