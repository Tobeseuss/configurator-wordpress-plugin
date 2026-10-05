<?php
/**
 * موتور ویرایش درخت کانفیگ هوآوی (hw_ctree.xml) با DOM.
 *
 * ساختار و نام attributeها مستقیماً از کانفیگ واقعی HG8120C استخراج شده است
 * (research/pulled_ct.xml). موتور دفاعی نوشته شده: فقط attributeهای شناخته‌شده
 * را دست می‌زند و برای بخش‌های آزمایش‌نشده (WiFi روی مدل‌های دیگر) تغییرات
 * محدود به مقادیر موجود می‌ماند.
 *
 * @package configrator
 */

if ( ! defined( 'ABSPATH' ) ) {
        exit;
}

class Configrator_XmlMod {

        /** @var DOMDocument */
        private $dom;

        /** @var DOMElement */
        private $root;

        /** @var bool آیا فایل اصلی با اعلان <?xml شروع می‌شد */
        private $had_declaration = false;

        /** @var array خلاصه تغییرات اعمال‌شده (برای لاگ/رابط کاربری) */
        private $changes = array();

        /**
         * بارگذاری XML.
         *
         * @param string $xml محتوای XML.
         * @throws RuntimeException در صورت نامعتبر بودن.
         */
        public function load( $xml ) {
                $this->had_declaration = 0 === strpos( ltrim( $xml ), '<?xml' );
                $dom = new DOMDocument();
                $dom->preserveWhiteSpace = false;
                if ( ! $dom->loadXML( $xml, LIBXML_NONET | LIBXML_NOERROR ) ) {
                        throw new RuntimeException( 'xml: parse failed — file is not a valid config tree' );
                }
                $root = $dom->documentElement;
                if ( ! $root || 'InternetGatewayDevice' !== $root->nodeName ) {
                        throw new RuntimeException( 'xml: unexpected root <' . ( $root ? $root->nodeName : '?' ) . '> — not a Huawei config tree' );
                }
                $this->dom  = $dom;
                $this->root = $root;
                return $this;
        }

        /**
         * خروجی نهایی XML (برای gzip و جایگزینی روی مودم).
         *
         * @return string
         */
        public function save() {
                $out = $this->dom->saveXML();
                if ( ! $this->had_declaration && 0 === strpos( $out, '<?xml' ) ) {
                        $end = strpos( $out, '?>' );
                        if ( false !== $end ) {
                                $out = ltrim( substr( $out, $end + 2 ) );
                        }
                }
                return $out;
        }

        public function get_changes() {
                return $this->changes;
        }

        private function add_change( $msg ) {
                $this->changes[] = $msg;
        }

        /**
         * اعمال تنظیمات TR-069 روی ManagementServer.
         *
         * @param array $p کلیدها: enable,url,user,pass,cr_user,cr_pass,interval,inform_time,dscp.
         */
        public function set_management_server( $p ) {
                $ms = $this->find_child( $this->root, 'ManagementServer' );
                if ( ! $ms ) {
                        throw new RuntimeException( 'xml: ManagementServer node not found' );
                }
                $map = array(
                        'EnableCWMP'               => isset( $p['enable'] ) ? ( $p['enable'] ? '1' : '0' ) : null,
                        'URL'                      => isset( $p['url'] ) && '' !== $p['url'] ? $p['url'] : null,
                        'Username'                 => isset( $p['user'] ) && '' !== $p['user'] ? $p['user'] : null,
                        'Password'                 => isset( $p['pass'] ) && '' !== $p['pass'] ? $p['pass'] : null,
                        'ConnectionRequestUsername' => isset( $p['cr_user'] ) && '' !== $p['cr_user'] ? $p['cr_user'] : null,
                        'ConnectionRequestPassword' => isset( $p['cr_pass'] ) && '' !== $p['cr_pass'] ? $p['cr_pass'] : null,
                        'PeriodicInformEnable'     => isset( $p['interval'] ) ? '1' : null,
                        'PeriodicInformInterval'   => isset( $p['interval'] ) && $p['interval'] > 0 ? (string) (int) $p['interval'] : null,
                        // زمان Inform دوره‌ای (خالی = پاک‌شدن مقدار موجود در صورت ارسال صریح کلید).
                        'PeriodicInformTime'       => array_key_exists( 'inform_time', (array) $p ) ? (string) $p['inform_time'] : null,
                        // علامت‌گذاری DSCP بسته‌های CWMP.
                        'X_HW_DSCP'                => isset( $p['dscp'] ) ? (string) (int) $p['dscp'] : null,
                );
                foreach ( $map as $attr => $val ) {
                        if ( null === $val ) {
                                continue;
                        }
                        if ( ! $ms->hasAttribute( $attr ) ) {
                                continue; // دفاعی: فقط کلیدهای شناخته‌شده مدل.
                        }
                        $old = $ms->getAttribute( $attr );
                        $ms->setAttribute( $attr, $val );
                        $this->add_change( "TR-069: {$attr} → " . ( strlen( $val ) > 40 ? substr( $val, 0, 40 ) . '…' : $val ) . ( '' !== $old ? ' (قبلی: ' . ( strlen( $old ) > 20 ? '[مخفی]' : $old ) . ')' : '' ) );
                }
                // اتصال پیش‌فرض TR-069 از WAN اینترنت یا WAN مخصوص — بر عهده رِسیپی WAN.
        }

        /**
         * اعمال رِسیپی WANها. هر آیتم:
         * ['service'=>'INTERNET', 'type'=>'ppp'|'ip', 'vlan'=>'800', 'pri'=>'0',
         *   'bind'=>'LAN1,LAN2', 'ppp_user'=>..., 'ppp_pass'=>..., 'nat'=>1,
         *   'addressing'=>'DHCP', 'enabled'=>1]
         *
         * @param array $wans فهرست WANها.
         */
        public function apply_wan_recipe( $wans ) {
                $condevs = $this->root->getElementsByTagName( 'WANConnectionDeviceInstance' );
                foreach ( $wans as $wan ) {
                        if ( empty( $wan['service'] ) ) {
                                continue;
                        }
                        $svc = strtoupper( $wan['service'] );
                        $existing = $this->find_wan_by_service( $svc );
                        if ( $existing ) {
                                $this->update_wan_instance( $existing, $wan );
                                $this->add_change( "WAN {$svc}: به‌روزرسانی شد (instance موجود)" );
                        } else {
                                $new = $this->create_wan_instance( $wan );
                                $this->add_change( "WAN {$svc}: ساخته شد (instance {$new})" );
                        }
                }
        }

        /**
         * یافتن WANConnectionDeviceInstance با سرویس مشخص.
         *
         * @param string $service توکن سرویس مثل INTERNET / TR069 / VOIP.
         * @return DOMElement|null
         */
        private function find_wan_by_service( $service ) {
                foreach ( $this->root->getElementsByTagName( 'WANConnectionDeviceInstance' ) as $cdev ) {
                        foreach ( array( 'WANPPPConnectionInstance', 'WANIPConnectionInstance' ) as $type ) {
                                foreach ( $cdev->getElementsByTagName( $type ) as $inst ) {
                                        // فقط X_HW_SERVICELIST معیار است؛ ExServiceList فهرست قابلیت‌هاست نه انتساب.
                                        $list   = strtoupper( (string) $inst->getAttribute( 'X_HW_SERVICELIST' ) );
                                        $tokens = preg_split( '/[_]+/', $list, -1, PREG_SPLIT_NO_EMPTY );
                                        if ( in_array( $service, $tokens, true ) ) {
                                                return $cdev;
                                        }
                                }
                        }
                }
                return null;
        }

        /**
         * به‌روزرسانی یک WAN موجود.
         *
         * @param DOMElement $cdev گره WANConnectionDeviceInstance.
         * @param array      $wan  رِسیپی.
         */
        private function update_wan_instance( DOMElement $cdev, $wan ) {
                $is_ppp = ( 'ppp' === strtolower( $wan['type'] ) );
                $inst   = $cdev->getElementsByTagName( $is_ppp ? 'WANPPPConnectionInstance' : 'WANIPConnectionInstance' )->item( 0 );
                if ( ! $inst ) {
                        // نوع متفاوت است؛ اولین instance موجود را می‌گیریم.
                        $nodes = $cdev->getElementsByTagName( 'WANPPPConnectionInstance' );
                        $inst  = $nodes->length ? $nodes->item( 0 ) : $cdev->getElementsByTagName( 'WANIPConnectionInstance' )->item( 0 );
                        $is_ppp = $nodes->length ? true : false;
                }
                if ( ! $inst ) {
                        throw new RuntimeException( 'xml: WAN instance node missing' );
                }
                $this->set_attrs( $inst, array(
                        'Enable'             => ! empty( $wan['enabled'] ) ? '1' : '0',
                        'ConnectionType'     => 'IP_Routed',
                        'NATEnabled'         => ! empty( $wan['nat'] ) ? '1' : '0',
                        'X_HW_SERVICELIST'   => strtoupper( $wan['service'] ),
                        'X_HW_VLAN'          => isset( $wan['vlan'] ) ? (string) $wan['vlan'] : null,
                        'X_HW_PRI'           => isset( $wan['pri'] ) ? (string) $wan['pri'] : null,
                        'X_HW_BindPhyPortInfo' => isset( $wan['bind'] ) ? (string) $wan['bind'] : null,
                        'X_HW_TR069FLAG'     => ( 'TR069' === strtoupper( $wan['service'] ) ) ? '1' : null,
                        // --- فیلدهای توسعه‌یافته یارا (فقط attributeهای موجود در همان فریمور) ---
                        'X_HW_ExServiceList' => isset( $wan['ex_service'] ) ? strtoupper( (string) $wan['ex_service'] ) : null,
                        'X_HW_VLANMode'      => isset( $wan['vlan_enable'] ) ? ( ! empty( $wan['vlan_enable'] ) ? '2' : '0' ) : null,
                        'X_HW_PriPolicy'     => isset( $wan['dot1p_policy'] ) && '' !== (string) $wan['dot1p_policy'] ? (string) $wan['dot1p_policy'] : null,
                        'X_HW_LcpEchoReqCheck' => isset( $wan['lcp'] ) ? ( ! empty( $wan['lcp'] ) ? '1' : '0' ) : null,
                        'X_HW_ConnectionControl' => isset( $wan['bind_all'] ) ? ( ! empty( $wan['bind_all'] ) ? '4294967295' : '0' ) : null,
                        'X_HW_NatType'       => isset( $wan['nat_type'] ) && '' !== (string) $wan['nat_type'] ? (string) $wan['nat_type'] : null,
                        'DNSOverrideAllowed' => isset( $wan['dns_override'] ) ? ( ! empty( $wan['dns_override'] ) ? '1' : '0' ) : null,
                        'X_HW_MultiCastVLAN' => isset( $wan['mcast_vlan'] ) ? ( '' === (string) $wan['mcast_vlan'] ? '4294967295' : (string) $wan['mcast_vlan'] ) : null,
                        'X_HW_IPMode'        => isset( $wan['protocol'] ) ? $this->ip_mode_value( $wan['protocol'], 'mode' ) : null,
                        'X_HW_IPv4Enable'    => isset( $wan['protocol'] ) ? $this->ip_mode_value( $wan['protocol'], 'v4' ) : null,
                        'X_HW_IPv6Enable'    => isset( $wan['protocol'] ) ? $this->ip_mode_value( $wan['protocol'], 'v6' ) : null,
                        'X_HW_VenderClassID' => ( ! $is_ppp && isset( $wan['vendor_id'] ) ) ? (string) $wan['vendor_id'] : null,
                        'X_HW_ClientID'      => ( ! $is_ppp && isset( $wan['user_id'] ) ) ? (string) $wan['user_id'] : null,
                ) );
                if ( $is_ppp ) {
                        $this->set_attrs( $inst, array(
                                'Username' => isset( $wan['ppp_user'] ) && '' !== $wan['ppp_user'] ? $wan['ppp_user'] : null,
                                'Password' => isset( $wan['ppp_pass'] ) && '' !== $wan['ppp_pass'] ? $wan['ppp_pass'] : null,
                                'TransportType' => 'PPPoE',
                                // MRU فقط برای PPP (در IPoE معادل MTU است — در شاخه دیگر).
                                'MaxMRUSize' => isset( $wan['mru'] ) && '' !== (string) $wan['mru'] ? (string) $wan['mru'] : null,
                        ) );
                } else {
                        $this->set_attrs( $inst, array(
                                'AddressingType' => isset( $wan['addressing'] ) ? $wan['addressing'] : 'DHCP',
                                // MTU فقط برای WAN نوع IP.
                                'MaxMTUSize' => isset( $wan['mtu'] ) && '' !== (string) $wan['mtu'] ? (string) $wan['mtu'] : null,
                        ) );
                }
        }

        /**
         * نگاشت نوع پروتکل رِسیپی به مقادیر دستگاه (X_HW_IPMode / IPv4Enable / IPv6Enable).
         * مقادیر واقعی از کانفیگ HG8120C: IPMode=0 با IPv4Enable=1 و IPv6Enable=0.
         *
         * @param string $protocol ipv4|ipv6|dual.
         * @param string $what     mode|v4|v6.
         * @return string|null
         */
        private function ip_mode_value( $protocol, $what ) {
                $map = array(
                        'ipv4' => array( 'mode' => '0', 'v4' => '1', 'v6' => '0' ),
                        'ipv6' => array( 'mode' => '1', 'v4' => '0', 'v6' => '1' ),
                        'dual' => array( 'mode' => '2', 'v4' => '1', 'v6' => '1' ),
                );
                $p = strtolower( (string) $protocol );
                return $map[ $p ][ $what ] ?? null;
        }

        /**
         * ساخت WANConnectionDeviceInstance جدید با ساختار کامل (قالب از کانفیگ واقعی).
         *
         * @param array $wan رِسیپی.
         * @return int شناسه instance جدید.
         */
        private function create_wan_instance( $wan ) {
                $cdevs = $this->root->getElementsByTagName( 'WANConnectionDeviceInstance' );
                if ( 0 === $cdevs->length ) {
                        throw new RuntimeException( 'xml: no WANConnectionDevice container found' );
                }
                $parent_set = $cdevs->item( 0 )->parentNode; // WANConnectionDevice.
                $max_id = 0;
                $max_mac = 0;
                foreach ( $cdevs as $c ) {
                        $max_id = max( $max_id, (int) $c->getAttribute( 'InstanceID' ) );
                        $max_mac = max( $max_mac, $this->max_macid_of( $c ) );
                }
                $new_id = $max_id + 1;
                $is_ppp = ( 'ppp' === strtolower( $wan['type'] ) );

                $cdev = $this->dom->createElement( 'WANConnectionDeviceInstance' );
                $cdev->setAttribute( 'InstanceID', (string) $new_id );
                $cdev->setAttribute( 'WANIPConnectionNumberOfEntries', $is_ppp ? '0' : '1' );
                $cdev->setAttribute( 'WANPPPConnectionNumberOfEntries', $is_ppp ? '1' : '0' );
                $cdev->setAttribute( 'X_HW_CU_VLANEnabled', '0' );
                $cdev->setAttribute( 'X_HW_CU_VLAN', '0' );
                $cdev->setAttribute( 'X_HW_CU_802_1p', '0' );

                $wrapper = $this->dom->createElement( $is_ppp ? 'WANPPPConnection' : 'WANIPConnection' );
                $wrapper->setAttribute( 'NumberOfInstances', '1' );
                $inst = $this->dom->createElement( $is_ppp ? 'WANPPPConnectionInstance' : 'WANIPConnectionInstance' );
                $inst->setAttribute( 'InstanceID', '1' );
                $inst->setAttribute( 'Enable', '1' );
                $inst->setAttribute( 'Reset', '0' );
                $inst->setAttribute( 'ConnectionType', 'IP_Routed' );
                $inst->setAttribute( 'Name', '' );
                $inst->setAttribute( 'NATEnabled', ! empty( $wan['nat'] ) ? '1' : '0' );
                $inst->setAttribute( 'X_HW_SERVICELIST', strtoupper( $wan['service'] ) );
                $inst->setAttribute( 'X_HW_VLAN', isset( $wan['vlan'] ) ? (string) $wan['vlan'] : '0' );
                $inst->setAttribute( 'X_HW_PRI', isset( $wan['pri'] ) ? (string) $wan['pri'] : '0' );
                $inst->setAttribute( 'X_HW_MultiCastVLAN', '4294967295' );
                $inst->setAttribute( 'X_HW_ConnectionControl', '4294967295' );
                $inst->setAttribute( 'X_HW_IPMode', '0' );
                $inst->setAttribute( 'X_HW_IPv4Enable', '1' );
                $inst->setAttribute( 'X_HW_IPv6Enable', '0' );
                $inst->setAttribute( 'X_HW_TR069FLAG', 'TR069' === strtoupper( $wan['service'] ) ? '1' : '0' );
                $inst->setAttribute( 'X_HW_PriPolicy', 'Specified' );
                $inst->setAttribute( 'X_HW_DefaultPri', '0' );
                $inst->setAttribute( 'X_HW_MacId', (string) ( $max_mac + 1 ) );
                $inst->setAttribute( 'X_HW_WanId', '0' );
                $inst->setAttribute( 'X_HW_LanDhcpEnable', '1' );
                $inst->setAttribute( 'X_HW_E8C_LanInterface', '' );
                $inst->setAttribute( 'X_HW_ExServiceList', '' );
                $inst->setAttribute( 'X_HW_NatType', '0' );
                $inst->setAttribute( 'X_HW_IPForwardList', '' );
                $inst->setAttribute( 'X_HW_BindPhyPortInfo', isset( $wan['bind'] ) ? (string) $wan['bind'] : '' );
                $inst->setAttribute( 'X_HW_RemoteWanInfo', '' );
                $inst->setAttribute( 'X_HW_UnnumberedModel', '0' );
                $inst->setAttribute( 'X_HW_Flag', '0' );
                $inst->setAttribute( 'X_HW_LowerLayers', '' );
                $inst->setAttribute( 'X_HW_VLANMode', '2' );
                $inst->setAttribute( 'X_HW_UpPortId', '0' );
                $inst->setAttribute( 'X_HW_Tr069Invisible', '0' );
                $inst->setAttribute( 'X_HW_IGMPEnable', '0' );
                $inst->setAttribute( 'X_HW_IPv6_PortForwardNumberOfEntries', '0' );

                if ( $is_ppp ) {
                        $inst->setAttribute( 'PossibleConnectionTypes', 'IP_Routed,PPPoE_Bridged' );
                        $inst->setAttribute( 'PPPoESessionID', '0' );
                        $inst->setAttribute( 'AutoDisconnectTime', '0' );
                        $inst->setAttribute( 'IdleDisconnectTime', '180' );
                        $inst->setAttribute( 'WarnDisconnectDelay', '0' );
                        $inst->setAttribute( 'RSIPAvailable', '0' );
                        $inst->setAttribute( 'Username', isset( $wan['ppp_user'] ) ? (string) $wan['ppp_user'] : '' );
                        $inst->setAttribute( 'Password', isset( $wan['ppp_pass'] ) ? (string) $wan['ppp_pass'] : '' );
                        $inst->setAttribute( 'PPPEncryptionProtocol', 'None' );
                        $inst->setAttribute( 'PPPCompressionProtocol', 'None' );
                        $inst->setAttribute( 'PPPAuthenticationProtocol', 'PAP' );
                        $inst->setAttribute( 'RemoteIPAddress', '' );
                        $inst->setAttribute( 'MaxMRUSize', '1492' );
                        $inst->setAttribute( 'DNSEnabled', '1' );
                        $inst->setAttribute( 'DNSOverrideAllowed', '0' );
                        $inst->setAttribute( 'DNSServers', '' );
                        $inst->setAttribute( 'MACAddressOverride', '0' );
                        $inst->setAttribute( 'TransportType', 'PPPoE' );
                        $inst->setAttribute( 'PPPoEACName', '' );
                        $inst->setAttribute( 'PPPoEServiceName', '' );
                        $inst->setAttribute( 'ConnectionTrigger', 'AlwaysOn' );
                        $inst->setAttribute( 'RouteProtocolRx', 'Off' );
                        $inst->setAttribute( 'PPPLCPEcho', '30' );
                        $inst->setAttribute( 'PPPLCPEchoRetry', '6' );
                        $inst->setAttribute( 'ShapingRate', '-1' );
                        $inst->setAttribute( 'ShapingBurstSize', '0' );
                        $inst->setAttribute( 'PortMappingNumberOfEntries', '0' );
                        $inst->setAttribute( 'PortTriggerNumberOfEntries', '0' );
                        $inst->setAttribute( 'X_HW_IPv6MultiCastVLAN', '-1' );
                        $inst->setAttribute( 'X_HW_E8C_DsliteEnable', '0' );
                        $inst->setAttribute( 'X_HW_E8C_DsliteMode', '0' );
                        $inst->setAttribute( 'X_HW_E8C_DsliteAftr', '' );
                        $inst->setAttribute( 'X_HW_LcpEchoReqCheck', '0' );
                        $inst->setAttribute( 'X_HW_E8C_IPv6IPAddress', '' );
                        $inst->setAttribute( 'X_HW_E8C_IPv6IPAddressOrigin', 'AutoConfigured' );
                        $inst->setAttribute( 'X_HW_E8C_IPv6DNSServers', '' );
                        $inst->setAttribute( 'X_HW_E8C_DefaultIPv6Gateway', '' );
                        $inst->setAttribute( 'X_HW_E8C_IPv6PrefixOrigin', 'PrefixDelegation' );
                        $inst->setAttribute( 'X_HW_E8C_IPv6PrefixDelegationEnabled', '0' );
                        $inst->setAttribute( 'X_HW_Dnsv4ProxyForV6', '0' );
                        $inst->setAttribute( 'X_HW_IdleDetectMode', 'DetectBidirectionally' );
                        $inst->setAttribute( 'X_HW_CU_IPForwardModeEnabled', '0' );
                        $inst->setAttribute( 'X_HW_CU_IGMPProxyEnable', '0' );
                        $inst->setAttribute( 'X_HW_IPv6PppUp', '0' );
                        $inst->setAttribute( 'X_HW_DHCPv6ForAddress', '0' );
                        $inst->setAttribute( 'X_HW_RouteProtocolRxMode', 'Passive' );
                        $inst->setAttribute( 'X_HW_RouteProtocolAuthMode', 'Off' );
                        $inst->setAttribute( 'X_HW_RouteProtocolAuthKey', '' );
                        $inst->setAttribute( 'X_HW_TDE_IPv6AddressPrefixLength', '64' );
                        $inst->setAttribute( 'X_HW_TDE_IPv6AddressingType', 'SLAAC' );
                } else {
                        $inst->setAttribute( 'PossibleConnectionTypes', 'IP_Routed,IP_Bridged' );
                        $inst->setAttribute( 'LastConnectionError', 'ERROR_NONE' );
                        $inst->setAttribute( 'AutoDisconnectTime', '0' );
                        $inst->setAttribute( 'IdleDisconnectTime', '0' );
                        $inst->setAttribute( 'WarnDisconnectDelay', '0' );
                        $inst->setAttribute( 'RSIPAvailable', '0' );
                        $inst->setAttribute( 'AddressingType', isset( $wan['addressing'] ) ? $wan['addressing'] : 'DHCP' );
                        $inst->setAttribute( 'DNSEnabled', '1' );
                        $inst->setAttribute( 'DNSOverrideAllowed', '0' );
                        $inst->setAttribute( 'DNSServers', '' );
                        $inst->setAttribute( 'MaxMTUSize', '1500' );
                        $inst->setAttribute( 'MACAddressOverride', '0' );
                        $inst->setAttribute( 'ConnectionTrigger', 'AlwaysOn' );
                        $inst->setAttribute( 'RouteProtocolRx', 'Off' );
                        $inst->setAttribute( 'ShapingRate', '-1' );
                        $inst->setAttribute( 'ShapingBurstSize', '0' );
                        $inst->setAttribute( 'PortMappingNumberOfEntries', '0' );
                        $inst->setAttribute( 'PortTriggerNumberOfEntries', '0' );
                        $inst->setAttribute( 'X_HW_IPv6MultiCastVLAN', '-1' );
                        $inst->setAttribute( 'X_HW_VenderClassID', '' );
                        $inst->setAttribute( 'X_HW_DHCPLeaseTime', '0' );
                        $inst->setAttribute( 'X_HW_NTPServer', '' );
                        $inst->setAttribute( 'X_HW_TimeZoneInfo', '' );
                        $inst->setAttribute( 'X_HW_SIPServer', '' );
                        $inst->setAttribute( 'X_HW_StaticRouteInfo', '' );
                        $inst->setAttribute( 'X_HW_VendorInfo', '' );
                        $inst->setAttribute( 'X_HW_ClientID', '' );
                        $inst->setAttribute( 'X_HW_E8C_DsliteEnable', '0' );
                        $inst->setAttribute( 'X_HW_E8C_DsliteMode', '0' );
                        $inst->setAttribute( 'X_HW_E8C_DsliteAftr', '' );
                        $inst->setAttribute( 'X_HW_E8C_IPv6IPAddress', '' );
                        $inst->setAttribute( 'X_HW_E8C_IPv6IPAddressOrigin', 'AutoConfigured' );
                        $inst->setAttribute( 'X_HW_E8C_IPv6DNSServers', '' );
                        $inst->setAttribute( 'X_HW_E8C_DefaultIPv6Gateway', '' );
                        $inst->setAttribute( 'X_HW_E8C_IPv6PrefixOrigin', 'PrefixDelegation' );
                        $inst->setAttribute( 'X_HW_E8C_IPv6PrefixDelegationEnabled', '0' );
                        $inst->setAttribute( 'X_HW_Dnsv4ProxyForV6', '0' );
                        $inst->setAttribute( 'X_HW_CU_IPForwardModeEnabled', '0' );
                        $inst->setAttribute( 'X_HW_CU_IGMPProxyEnable', '0' );
                        $inst->setAttribute( 'X_HW_IPv6PppUp', '0' );
                        $inst->setAttribute( 'X_HW_DHCPv6ForAddress', '0' );
                        $inst->setAttribute( 'X_HW_RouteProtocolRxMode', 'Passive' );
                        $inst->setAttribute( 'X_HW_RouteProtocolAuthMode', 'Off' );
                        $inst->setAttribute( 'X_HW_RouteProtocolAuthKey', '' );
                        $inst->setAttribute( 'X_HW_TDE_IPv6AddressPrefixLength', '64' );
                        $inst->setAttribute( 'X_HW_TDE_IPv6AddressingType', 'SLAAC' );
                        $inst->setAttribute( 'X_HW_IPoEName', '' );
                        $inst->setAttribute( 'X_HW_IPoEPassword', '' );
                }

                // اعمال مقادیر رِسیپی روی فیلدهای توسعه‌یافته یارا (روی قالب پیش‌فرض).
                $this->set_attrs( $inst, array(
                        'X_HW_ExServiceList' => isset( $wan['ex_service'] ) ? strtoupper( (string) $wan['ex_service'] ) : null,
                        'X_HW_VLANMode'      => isset( $wan['vlan_enable'] ) ? ( ! empty( $wan['vlan_enable'] ) ? '2' : '0' ) : null,
                        'X_HW_PriPolicy'     => isset( $wan['dot1p_policy'] ) && '' !== (string) $wan['dot1p_policy'] ? (string) $wan['dot1p_policy'] : null,
                        'X_HW_PRI'           => isset( $wan['dot1p'] ) && '' !== (string) $wan['dot1p'] ? (string) $wan['dot1p'] : null,
                        'X_HW_LcpEchoReqCheck' => isset( $wan['lcp'] ) ? ( ! empty( $wan['lcp'] ) ? '1' : '0' ) : null,
                        'X_HW_ConnectionControl' => isset( $wan['bind_all'] ) ? ( ! empty( $wan['bind_all'] ) ? '4294967295' : '0' ) : null,
                        'X_HW_NatType'       => isset( $wan['nat_type'] ) && '' !== (string) $wan['nat_type'] ? (string) $wan['nat_type'] : null,
                        'DNSOverrideAllowed' => isset( $wan['dns_override'] ) ? ( ! empty( $wan['dns_override'] ) ? '1' : '0' ) : null,
                        'X_HW_MultiCastVLAN' => isset( $wan['mcast_vlan'] ) ? ( '' === (string) $wan['mcast_vlan'] ? '4294967295' : (string) $wan['mcast_vlan'] ) : null,
                        'X_HW_IPMode'        => isset( $wan['protocol'] ) ? $this->ip_mode_value( $wan['protocol'], 'mode' ) : null,
                        'X_HW_IPv4Enable'    => isset( $wan['protocol'] ) ? $this->ip_mode_value( $wan['protocol'], 'v4' ) : null,
                        'X_HW_IPv6Enable'    => isset( $wan['protocol'] ) ? $this->ip_mode_value( $wan['protocol'], 'v6' ) : null,
                ) );
                if ( $is_ppp ) {
                        $this->set_attrs( $inst, array(
                                'MaxMRUSize' => isset( $wan['mru'] ) && '' !== (string) $wan['mru'] ? (string) $wan['mru'] : null,
                        ) );
                } else {
                        $this->set_attrs( $inst, array(
                                'MaxMTUSize'         => isset( $wan['mtu'] ) && '' !== (string) $wan['mtu'] ? (string) $wan['mtu'] : null,
                                'X_HW_VenderClassID' => isset( $wan['vendor_id'] ) ? (string) $wan['vendor_id'] : null,
                                'X_HW_ClientID'      => isset( $wan['user_id'] ) ? (string) $wan['user_id'] : null,
                        ) );
                }

                $wrapper->appendChild( $inst );
                $cdev->appendChild( $wrapper );
                $parent_set->appendChild( $cdev );

                // به‌روزرسانی شمارنده‌ها (NumberOfInstances روی کانتینر، تعداد کل روی WANDeviceInstance).
                $container = $parent_set; // WANConnectionDevice.
                $count = 0;
                foreach ( $container->childNodes as $n ) {
                        if ( $n instanceof DOMElement && 'WANConnectionDeviceInstance' === $n->nodeName ) {
                                $count++;
                        }
                }
                $container->setAttribute( 'NumberOfInstances', (string) $count );
                $wan_dev_instance = $this->root->getElementsByTagName( 'WANDeviceInstance' )->item( 0 );
                if ( $wan_dev_instance ) {
                        $wan_dev_instance->setAttribute( 'WANConnectionNumberOfEntries', (string) $count );
                }
                return $new_id;
        }

        private function max_macid_of( DOMElement $cdev ) {
                $max = 0;
                foreach ( array( 'WANPPPConnectionInstance', 'WANIPConnectionInstance' ) as $t ) {
                        foreach ( $cdev->getElementsByTagName( $t ) as $i ) {
                                $max = max( $max, (int) $i->getAttribute( 'X_HW_MacId' ) );
                        }
                }
                return $max;
        }

        /**
         * اعمال وایفای روی مدل‌های WiFiدار. اگر مدل WiFi نداشته باشد، بدون خطا 0 برمی‌گرداند.
         *
         * @param array $bands فهرست ['ssid'=>..., 'pass'=>...].
         * @return int تعداد باند تغییر یافته.
         */
        public function apply_wifi( $bands ) {
                $wlan_insts = $this->root->getElementsByTagName( 'WLANConfigurationInstance' );
                if ( 0 === $wlan_insts->length ) {
                        $this->add_change( 'WiFi: مودم بخش WLAN ندارد — رد شد' );
                        return 0;
                }
                $applied = 0;
                $idx     = 0;
                foreach ( $wlan_insts as $inst ) {
                        if ( $idx >= count( $bands ) ) {
                                break;
                        }
                        $band = $bands[ $idx++ ];
                        // فقط attributeهای موجود دست می‌خورند (مسیر آزمایش‌نشده).
                        foreach ( $inst->attributes as $attr ) {
                                $name = $attr->nodeName;
                                if ( 'SSID' === $name || 'SSIDsuffix' === $name ) {
                                        $inst->setAttribute( $name, $band['ssid'] );
                                }
                                if ( 'KeyPassphrase' === $name ) {
                                        $inst->setAttribute( $name, $band['pass'] );
                                }
                                if ( 'BeaconType' === $name ) {
                                        $inst->setAttribute( 'BeaconType', '11i' ); // WPA2.
                                }
                        }
                        foreach ( $inst->getElementsByTagName( 'PreSharedKeyInstance' ) as $psk ) {
                                if ( $psk->hasAttribute( 'PreSharedKey' ) ) {
                                        $psk->setAttribute( 'PreSharedKey', $band['pass'] );
                                }
                                if ( $psk->hasAttribute( 'KeyPassphrase' ) ) {
                                        $psk->setAttribute( 'KeyPassphrase', $band['pass'] );
                                }
                        }
                        $applied++;
                        $this->add_change( "WiFi باند {$idx}: SSID={$band['ssid']}، رمز {$band['pass']} اعمال شد" );
                }
                return $applied;
        }

        /**
         * آیا مدل بخش WLAN دارد؟
         *
         * @return bool
         */
        public function has_wifi() {
                return $this->root->getElementsByTagName( 'WLANConfigurationInstance' )->length > 0;
        }

        /**
         * مقادیر فعلی TR-069 (برای نمایش).
         *
         * @return array
         */
        public function get_management_server() {
                $ms = $this->find_child( $this->root, 'ManagementServer' );
                if ( ! $ms ) {
                        return array();
                }
                return array(
                        'EnableCWMP'     => $ms->getAttribute( 'EnableCWMP' ),
                        'URL'            => $ms->getAttribute( 'URL' ),
                        'Username'       => $ms->getAttribute( 'Username' ),
                        'PeriodicInformInterval' => $ms->getAttribute( 'PeriodicInformInterval' ),
                );
        }

        /**
         * خلاصه WANهای موجود (برای نمایش).
         *
         * @return array
         */
        public function list_wans() {
                $out = array();
                foreach ( $this->root->getElementsByTagName( 'WANConnectionDeviceInstance' ) as $cdev ) {
                        foreach ( array( 'WANPPPConnectionInstance' => 'PPPoE', 'WANIPConnectionInstance' => 'IP' ) as $t => $label ) {
                                foreach ( $cdev->getElementsByTagName( $t ) as $inst ) {
                                        $out[] = array(
                                                'instance' => $cdev->getAttribute( 'InstanceID' ),
                                                'type'     => $label,
                                                'service'  => $inst->getAttribute( 'X_HW_SERVICELIST' ),
                                                'vlan'     => $inst->getAttribute( 'X_HW_VLAN' ),
                                                'pri'      => $inst->getAttribute( 'X_HW_PRI' ),
                                                'enable'   => $inst->getAttribute( 'Enable' ),
                                                'user'     => $inst->getAttribute( 'Username' ),
                                                // فیلدهای توسعه‌یافته یارا (برای پیش‌فرض‌سازی اسکیما و گزارش verify).
                                                'ex_service'  => $inst->getAttribute( 'X_HW_ExServiceList' ),
                                                'mru'         => $inst->getAttribute( 'MaxMRUSize' ),
                                                'mtu'         => $inst->getAttribute( 'MaxMTUSize' ),
                                                'dot1p_policy' => $inst->getAttribute( 'X_HW_PriPolicy' ),
                                                'nat_type'    => $inst->getAttribute( 'X_HW_NatType' ),
                                                'lcp'         => $inst->getAttribute( 'X_HW_LcpEchoReqCheck' ),
                                                'dns_override' => $inst->getAttribute( 'DNSOverrideAllowed' ),
                                                'mcast_vlan'  => $inst->getAttribute( 'X_HW_MultiCastVLAN' ),
                                                'bind_all'    => $inst->getAttribute( 'X_HW_ConnectionControl' ),
                                                'addressing'  => $inst->getAttribute( 'AddressingType' ),
                                        );
                                }
                        }
                }
                return $out;
        }

        /**
         * تنظیم گروهی attributeها؛ مقدار null یعنی دست نخورده.
         *
         * @param DOMElement $el   گره.
         * @param array      $attrs نقشه نام→مقدار.
         */
        private function set_attrs( DOMElement $el, $attrs ) {
                foreach ( $attrs as $name => $val ) {
                        if ( null === $val ) {
                                continue;
                        }
                        if ( ! $el->hasAttribute( $name ) ) {
                                continue; // دفاعی: ساختار نسخه‌های دیگر را نشکن.
                        }
                        $el->setAttribute( $name, $val );
                }
        }

        private function find_child( DOMElement $parent, $name ) {
                foreach ( $parent->childNodes as $n ) {
                        if ( $n instanceof DOMElement && $n->nodeName === $name ) {
                                return $n;
                        }
                }
                return null;
        }

        /**
         * تولید مشخصات وایفای رندوم (SSID + رمز عددی ساده ۸ رقمی).
         *
         * @param string $prefix پیشوند SSID.
         * @param int    $pass_len طول رمز.
         * @return array ['ssid'=>, 'pass'=>]
         */
        public static function generate_wifi_credentials( $prefix = 'WiFi', $pass_len = 8 ) {
                $pass_len = max( 8, min( 12, (int) $pass_len ) );
                $alphabet = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
                $suffix   = '';
                for ( $i = 0; $i < 4; $i++ ) {
                        $suffix .= $alphabet[ random_int( 0, strlen( $alphabet ) - 1 ) ];
                }
                $pass = '';
                for ( $i = 0; $i < $pass_len; $i++ ) {
                        $pass .= ( 0 === $i ) ? (string) random_int( 1, 9 ) : (string) random_int( 0, 9 );
                }
                return array(
                        'ssid' => $prefix . '-' . $suffix,
                        'pass' => $pass,
                );
        }
}
