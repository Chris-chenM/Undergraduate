$log = Join-Path $PSScriptRoot '补测.txt'
Start-Transcript -Path $log -Force
ipconfig /displaydns | Select-Object -First 14
ipconfig /registerdns
ipconfig /flushdns
if ((Get-NetIPAddress -AddressFamily IPv4 -InterfaceAlias WLAN).IPAddress -contains '10.131.97.249') {
    $test = '192.0.2.45'
    if (!(Get-NetNeighbor -IPAddress $test -ErrorAction SilentlyContinue)) {
        try {
            arp -s 192.0.2.45 02-00-00-00-00-45 10.131.97.249
            arp -a 192.0.2.45
        } finally {
            arp -d 192.0.2.45 10.131.97.249
            arp -a 192.0.2.45
        }
    }
    if (!(Get-NetRoute -DestinationPrefix '192.0.2.45/32' -ErrorAction SilentlyContinue)) {
        try {
            route add 192.0.2.45 mask 255.255.255.255 10.131.97.206 metric 45
            route print 192.0.2.45
            route change 192.0.2.45 mask 255.255.255.255 10.131.97.206 metric 50
            route print 192.0.2.45
        } finally {
            route delete 192.0.2.45 mask 255.255.255.255 10.131.97.206
            route print 192.0.2.45
        }
    }
}
Stop-Transcript
