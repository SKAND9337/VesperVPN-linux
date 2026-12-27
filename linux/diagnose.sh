#!/usr/bin/env bash
# Read-only host checks. No sudo, DNS changes, firewall changes or IP echo service.
set -u
export LC_ALL=C

drops() {
    awk '$1=="TcpExt:" {
        if (!column) {
            for(i=2;i<=NF;i++) if($i=="IPReversePathFilter") column=i
        } else { print $column; exit }
    }' /proc/net/netstat
}

snapshot() {
    echo "--- $1 ---"
    local file dev before after route
    for file in /proc/sys/net/ipv4/conf/*/rp_filter; do
        dev=${file%/*}
        printf '%s=%s ' "${dev##*/}" "$(cat "$file")"
    done
    echo '(rp_filter)'
    route=$(ip -4 route get 1.1.1.1 2>/dev/null | awk 'NR==1 {for(i=1;i<NF;i++) if($i=="dev") print $(i+1)}')
    echo "IPv4 route to 1.1.1.1 via ${route:-unavailable}"
    nmcli -t -f NAME con show --active 2>/dev/null | grep -Ei '^(pvpn-|proton(vpn)?[-_])' | sed 's/.*/Proton-related profile active/'
    before=$(drops)
    curl -q --noproxy '*' -4 -sS -o /dev/null --max-time 8 \
        --resolve one.one.one.one:443:1.1.1.1 -w 'HTTPS without DNS  %{http_code}\n' https://one.one.one.one/
    if timeout 6 getent ahostsv4 example.com >/dev/null; then
        echo 'System DNS lookup succeeded'
    else
        echo 'System DNS lookup failed'
    fi
    curl -q --noproxy '*' -4 -sS -o /dev/null --max-time 8 \
        -w 'HTTPS with DNS     %{http_code}\n' https://example.com/
    after=$(drops)
    if [[ -n $before && -n $after ]]; then
        echo "IPv4 reverse-path drops during test: $((after-before))"
    else
        echo 'Reverse-path counter unavailable'
    fi
}
if [[ ${1:-} == --once ]]; then snapshot 'Current connection'; exit; fi
echo 'Keep the VPN disconnected for the first check.'
snapshot 'Before VPN'
read -r -p 'Connect Vesper in System VPN mode, wait 10 seconds, then press Enter here. ' || exit 1
snapshot 'During VPN'
echo 'Disconnect Vesper now. Share both results for comparison.'
