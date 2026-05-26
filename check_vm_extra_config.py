#!/usr/bin/env python3
"""
检查虚拟机的 extraConfig 属性，诊断 CustomizeVM_Task 的实际效果
"""

from pyVim.connect import SmartConnect, Disconnect
from pyVmomi import vim
import ssl
import yaml
import os


def load_config(config_path=None):
    """从 YAML 配置文件加载 vCenter 连接信息"""
    if config_path is None:
        config_path = os.path.join(os.path.dirname(__file__), 'test', 'config.yaml')
    
    if not os.path.exists(config_path):
        raise FileNotFoundError(f"配置文件不存在: {config_path}")
    
    with open(config_path, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)
    
    return config['vcenter']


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


def check_vm_extra_config(vm_name):
    """检查虚拟机的 extraConfig 属性"""
    config = load_config()
    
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
        
        content = si.RetrieveContent()
        
        # 获取虚拟机
        vm = get_obj(content, [vim.VirtualMachine], vm_name)
        if not vm:
            print(f"✗ 未找到虚拟机: {vm_name}")
            return
        
        print(f"虚拟机信息:")
        print(f"  名称: {vm.name}")
        print(f"  状态: {vm.runtime.powerState}")
        print(f"  MOID: {vm._moId}")
        
        # 检查 extraConfig
        print(f"\n所有 extraConfig 属性:")
        print("-" * 80)
        
        if hasattr(vm.config, 'extraConfig') and vm.config.extraConfig:
            for option in vm.config.extraConfig:
                value_preview = option.value[:100] if len(option.value) > 100 else option.value
                print(f"  {option.key}: {value_preview}")
        else:
            print("  (无 extraConfig 属性)")
        
        # 特别检查 guestinfo 相关属性
        print(f"\nguestinfo 相关属性:")
        print("-" * 80)
        
        guestinfo_keys = ['guestinfo.metadata', 'guestinfo.userdata', 
                          'guestinfo.metadata.encoding', 'guestinfo.userdata.encoding']
        
        for key in guestinfo_keys:
            found = False
            for option in vm.config.extraConfig:
                if option.key == key:
                    found = True
                    print(f"  ✓ {key}: {len(option.value)} 字节")
                    print(f"    内容预览: {option.value[:200]}...")
                    break
            if not found:
                print(f"  ✗ {key}: 未找到")
        
        # 检查所有 guestinfo.* 属性
        print(f"\n所有 guestinfo.* 属性:")
        print("-" * 80)
        
        guestinfo_attrs = []
        for option in vm.config.extraConfig:
            if option.key.startswith('guestinfo.'):
                guestinfo_attrs.append(option)
        
        if guestinfo_attrs:
            for option in guestinfo_attrs:
                print(f"  {option.key}: {len(option.value)} 字节")
        else:
            print("  (无 guestinfo.* 属性)")
        
        Disconnect(si)
        print("\n已断开连接。")
        
    except Exception as e:
        print(f"\n错误: {str(e)}")
        import traceback
        traceback.print_exc()


if __name__ == '__main__':
    import argparse
    
    parser = argparse.ArgumentParser(description='检查虚拟机的 extraConfig 属性')
    parser.add_argument('--vm-name', required=True, help='虚拟机名称')
    
    args = parser.parse_args()
    
    check_vm_extra_config(args.vm_name)