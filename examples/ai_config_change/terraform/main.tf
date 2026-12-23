# ニルヴァーナの擬似 Catalyst の Gi1/0/1 の description を Terraform で変える例。
# このリポジトリの作業環境では、プロバイダの配布元に届かず実行できていない(README 参照)。
#
# 前提:
#   1. ニルヴァーナを起動し、python ../enable_restconf.py で RESTCONF を有効にしておく
#   2. python restconf_proxy.py で中継を起動しておく(URL の形をニルヴァーナに合わせる)

terraform {
  required_providers {
    iosxe = {
      source = "CiscoDevNet/iosxe"
    }
  }
}

provider "iosxe" {
  username = "admin"   # ニルヴァーナの既定(NETLAB_AUTH_USER / NETLAB_AUTH_PASS)
  password = "admin"
  url      = "http://127.0.0.1:8443"   # restconf_proxy.py。HTTPS で起動したら https:// にする
  insecure = true                      # 自己署名証明書を使う場合
}

# ニルヴァーナは Cisco-IOS-XE-native モデル(iosxe_interface_ethernet など)を持たないので、
# 標準の ietf-interfaces を、パスを直接書ける汎用リソース iosxe_restconf で触る。
resource "iosxe_restconf" "gi1_0_1" {
  path = "ietf-interfaces:interfaces/interface=GigabitEthernet1%2F0%2F1"
  attributes = {
    name        = "GigabitEthernet1/0/1"
    description = var.description
  }
}

variable "description" {
  type    = string
  default = "Uplink to PC-1 (set by Terraform)"
}
