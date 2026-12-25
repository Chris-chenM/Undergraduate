from pathlib import Path
import sys, runpy, subprocess, threading, traceback
root = Path(__file__).resolve().parent
sys.path.insert(0, str(root / ".tools"))
try:
    from scapy.all import conf
    nic = conf.ifaces.dev_from_name("WLAN")
    gw = next((g for net, mask, g, name, ip, metric in conf.route.routes
               if mask == 0 and name == nic.network_name and g != '0.0.0.0'), None)
    if not gw:
        raise RuntimeError("WLAN 没有 IPv4 默认网关，请先连接无线网络。")
    src = next((root / "提交材料").rglob("ip_capture.py"))
    cmd = ["ping", "-n", "3", "-l", "32", "-i", "32", gw]
    print("本机", nic.ip, "  网关", gw, "\n自动执行", " ".join(cmd), flush=True)
    from scapy.all import sniff, IP
    show_packet = runpy.run_path(str(src))["show_packet"]
    job = threading.Timer(1, subprocess.run, args=(cmd,), kwargs={"stdout":subprocess.DEVNULL})
    job.start()
    try:
        packets = sniff(iface=nic, promisc=False, timeout=12, count=6,
                        filter=f"icmp and host {gw} and host {nic.ip}",
                        lfilter=lambda p: IP in p, prn=show_packet)
        print(f"共捕获 {len(packets)} 个 ICMP 包")
        if not packets:
            print("未捕获，请检查无线网络或使用答辩页内的实测记录。")
    finally:
        job.cancel()
        job.join()
except Exception:
    traceback.print_exc()
    print("请检查 WLAN 和抓包驱动，必要时改用答辩页内的实测记录。")
    sys.exit(1)

