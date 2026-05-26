#!/usr/bin/env python3
"""
vSphere 虚拟机模板获取脚本
连接 vCenter 8.0 并获取所有虚拟机模板
"""

from pyVim.connect import SmartConnect, Disconnect
from pyVmomi import vim
import ssl
import yaml
import os


def load_config(config_path=None):
    """从 YAML 配置文件加载 vCenter 连接信息"""
    if config_path is None:
        # 默认配置文件路径
        config_path = os.path.join(os.path.dirname(__file__), 'test', 'config.yaml')
    
    if not os.path.exists(config_path):
        raise FileNotFoundError(f"配置文件不存在: {config_path}")
    
    with open(config_path, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)
    
    return config['vcenter']


def get_all_templates(si):
    """获取 vCenter 中所有的虚拟机模板"""
    content = si.RetrieveContent()
    
    # 获取根文件夹
    root_folder = content.rootFolder
    
    templates = []
    
    # 递归遍历所有虚拟机，筛选出模板
    def find_templates_in_folder(folder):
        """递归查找文件夹中的模板"""
        for item in folder.childEntity:
            # 如果是数据中心，继续遍历
            if isinstance(item, vim.Datacenter):
                vm_folder = item.vmFolder
                find_templates_in_folder(vm_folder)
            # 如果是虚拟机，检查是否为模板
            elif isinstance(item, vim.VirtualMachine):
                if item.config.template:
                    templates.append({
                        'name': item.name,
                        'moid': item._moId,
                        'datacenter': get_parent_datacenter(item),
                        'path': get_vm_path(item)
                    })
            # 如果是文件夹，递归遍历
            elif hasattr(item, 'childEntity'):
                find_templates_in_folder(item)
    
    def get_parent_datacenter(vm):
        """获取虚拟机所属的数据中心"""
        parent = vm.parent
        while parent:
            if isinstance(parent, vim.Datacenter):
                return parent.name
            parent = parent.parent
        return 'Unknown'
    
    def get_vm_path(vm):
        """获取虚拟机的完整路径"""
        path = []
        current = vm.parent
        while current and not isinstance(current, vim.Datacenter):
            path.append(current.name)
            current = current.parent
        path.reverse()
        return '/'.join(path)
    
    # 开始遍历
    find_templates_in_folder(root_folder)
    
    return templates


def main():
    # 从配置文件加载连接信息
    try:
        config = load_config()
    except Exception as e:
        print(f"错误: 无法加载配置文件 - {str(e)}")
        return
    
    VCENTER_HOST = config['host']
    VCENTER_USER = config['username']
    VCENTER_PASSWORD = config['password']
    VCENTER_PORT = config.get('port', 443)
    
    # 禁用 SSL 证书验证（仅用于测试环境）
    context = ssl._create_unverified_context()
    
    try:
        # 连接到 vCenter
        print(f"正在连接到 vCenter: {VCENTER_HOST}...")
        print(f"使用用户名: {VCENTER_USER}")
        
        si = SmartConnect(
            host=VCENTER_HOST,
            user=VCENTER_USER,
            pwd=VCENTER_PASSWORD,
            port=VCENTER_PORT,
            sslContext=context
        )
        print(f"✓ 连接成功！\n")
        
        # 获取所有模板
        print("正在获取虚拟机模板...")
        templates = get_all_templates(si)
        
        # 打印结果
        if templates:
            print(f"\n共找到 {len(templates)} 个虚拟机模板:\n")
            print(f"{'序号':<6} {'模板名称':<40} {'数据中心':<20} {'路径'}")
            print("-" * 100)
            for idx, template in enumerate(templates, 1):
                print(f"{idx:<6} {template['name']:<40} {template['datacenter']:<20} {template['path']}")
        else:
            print("\n未找到任何虚拟机模板。")
        
        # 断开连接
        Disconnect(si)
        print("\n已断开连接。")
        
    except Exception as e:
        print(f"\n错误: {str(e)}")
        raise


if __name__ == '__main__':
    main()
