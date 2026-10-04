"""Config tree (hw_ctree.xml) modification engine — Python port of the PHP XmlMod."""
import xml.etree.ElementTree as ET


class XmlModError(Exception):
    pass


class XmlMod:
    def __init__(self):
        self.root = None

    def load(self, xml_string):
        try:
            self.root = ET.fromstring(xml_string)
        except ET.ParseError as e:
            raise XmlModError("xml parse failed: {}".format(e))
        if self.root.tag != "InternetGatewayDevice":
            raise XmlModError("unexpected root <{}> — not a Huawei config tree".format(self.root.tag))
        return self

    def save(self):
        return ET.tostring(self.root, encoding="unicode")

    # ---------- TR-069 ----------
    def get_management_server(self):
        ms = self.root.find("ManagementServer")
        if ms is None:
            return {}
        return {k: ms.get(k, "") for k in (
            "EnableCWMP", "URL", "Username", "PeriodicInformEnable", "PeriodicInformInterval")}

    def set_management_server(self, p):
        ms = self.root.find("ManagementServer")
        if ms is None:
            raise XmlModError("ManagementServer node not found")
        changes = []

        def set_attr(name, value):
            if value is None or name not in ms.attrib:
                return
            old = ms.get(name)
            ms.set(name, str(value))
            shown = str(value)[:40] + "…" if len(str(value)) > 40 else str(value)
            changes.append("TR-069: {} → {}".format(name, shown))

        set_attr("EnableCWMP", "1" if p.get("enable") else ("0" if "enable" in p else None))
        set_attr("URL", p.get("url"))
        set_attr("Username", p.get("user"))
        set_attr("Password", p.get("pass") or None)
        set_attr("ConnectionRequestUsername", p.get("cr_user"))
        set_attr("ConnectionRequestPassword", p.get("cr_pass") or None)
        if p.get("interval"):
            set_attr("PeriodicInformEnable", "1")
            set_attr("PeriodicInformInterval", str(int(p["interval"])))
        return changes

    # ---------- WANs ----------
    def list_wans(self):
        out = []
        for cdev in self.root.iter("WANConnectionDeviceInstance"):
            for tag, label in (("WANPPPConnectionInstance", "PPPoE"), ("WANIPConnectionInstance", "IP")):
                for inst in cdev.iter(tag):
                    out.append({
                        "instance": cdev.get("InstanceID"),
                        "type": label,
                        "service": inst.get("X_HW_SERVICELIST", ""),
                        "vlan": inst.get("X_HW_VLAN", ""),
                        "pri": inst.get("X_HW_PRI", ""),
                        "enable": inst.get("Enable", ""),
                        "user": inst.get("Username", ""),
                    })
        return out

    def _find_wan_by_service(self, service):
        for cdev in self.root.iter("WANConnectionDeviceInstance"):
            for tag in ("WANPPPConnectionInstance", "WANIPConnectionInstance"):
                for inst in cdev.iter(tag):
                    tokens = [t for t in inst.get("X_HW_SERVICELIST", "").upper().split("_") if t]
                    if service.upper() in tokens:
                        return cdev
        return None

    @staticmethod
    def _set_attrs(el, attrs):
        for name, val in attrs.items():
            if val is not None and name in el.attrib:
                el.set(name, str(val))

    def _update_wan(self, cdev, wan):
        is_ppp = wan.get("type") == "ppp"
        tag = "WANPPPConnectionInstance" if is_ppp else "WANIPConnectionInstance"
        inst = cdev.find(".//{}".format(tag))
        if inst is None:
            nodes = cdev.find(".//WANPPPConnectionInstance")
            inst = nodes if nodes is not None else cdev.find(".//WANIPConnectionInstance")
            is_ppp = inst.tag.endswith("PPPConnectionInstance")
        self._set_attrs(inst, {
            "Enable": "1" if wan.get("enabled") else "0",
            "ConnectionType": "IP_Routed",
            "NATEnabled": "1" if wan.get("nat") else "0",
            "X_HW_SERVICELIST": wan["service"].upper(),
            "X_HW_VLAN": wan.get("vlan"),
            "X_HW_PRI": wan.get("pri"),
            "X_HW_BindPhyPortInfo": wan.get("bind"),
            "X_HW_TR069FLAG": "1" if wan["service"].upper() == "TR069" else None,
        })
        if is_ppp:
            self._set_attrs(inst, {
                "Username": wan.get("ppp_user") or None,
                "Password": wan.get("ppp_pass") or None,
                "TransportType": "PPPoE",
            })
        else:
            self._set_attrs(inst, {"AddressingType": wan.get("addressing", "DHCP")})

    def _create_wan(self, wan):
        cdevs = list(self.root.iter("WANConnectionDeviceInstance"))
        if not cdevs:
            raise XmlModError("no WANConnectionDevice container")
        container = next(self.root.iter("WANConnectionDevice"))
        max_id = max(int(c.get("InstanceID", "0")) for c in cdevs)
        max_mac = 0
        for c in cdevs:
            for tag in ("WANPPPConnectionInstance", "WANIPConnectionInstance"):
                for i in c.iter(tag):
                    max_mac = max(max_mac, int(i.get("X_HW_MacId", "0")))
        new_id = max_id + 1
        is_ppp = wan.get("type") == "ppp"

        cdev = ET.SubElement(container, "WANConnectionDeviceInstance", {
            "InstanceID": str(new_id),
            "WANIPConnectionNumberOfEntries": "0" if is_ppp else "1",
            "WANPPPConnectionNumberOfEntries": "1" if is_ppp else "0",
            "X_HW_CU_VLANEnabled": "0", "X_HW_CU_VLAN": "0", "X_HW_CU_802_1p": "0",
        })
        wrapper = ET.SubElement(cdev, "WANPPPConnection" if is_ppp else "WANIPConnection",
                                {"NumberOfInstances": "1"})
        inst = ET.SubElement(wrapper, "WANPPPConnectionInstance" if is_ppp else "WANIPConnectionInstance",
                             {"InstanceID": "1"})
        common = {
            "Enable": "1" if wan.get("enabled") else "0", "Reset": "0",
            "ConnectionType": "IP_Routed", "Name": "",
            "NATEnabled": "1" if wan.get("nat") else "0",
            "X_HW_SERVICELIST": wan["service"].upper(),
            "X_HW_VLAN": str(wan.get("vlan", "0")), "X_HW_PRI": str(wan.get("pri", "0")),
            "X_HW_MultiCastVLAN": "4294967295", "X_HW_ConnectionControl": "4294967295",
            "X_HW_IPMode": "0", "X_HW_IPv4Enable": "1", "X_HW_IPv6Enable": "0",
            "X_HW_TR069FLAG": "1" if wan["service"].upper() == "TR069" else "0",
            "X_HW_PriPolicy": "Specified", "X_HW_DefaultPri": "0",
            "X_HW_MacId": str(max_mac + 1), "X_HW_WanId": "0", "X_HW_LanDhcpEnable": "1",
            "X_HW_E8C_LanInterface": "", "X_HW_ExServiceList": "", "X_HW_NatType": "0",
            "X_HW_IPForwardList": "", "X_HW_BindPhyPortInfo": str(wan.get("bind", "")),
            "X_HW_RemoteWanInfo": "", "X_HW_UnnumberedModel": "0", "X_HW_Flag": "0",
            "X_HW_LowerLayers": "", "X_HW_VLANMode": "2", "X_HW_UpPortId": "0",
            "X_HW_Tr069Invisible": "0", "X_HW_IGMPEnable": "0",
            "X_HW_IPv6_PortForwardNumberOfEntries": "0",
        }
        if is_ppp:
            common.update({
                "Username": str(wan.get("ppp_user", "")), "Password": str(wan.get("ppp_pass", "")),
                "PPPoESessionID": "0", "IdleDisconnectTime": "180", "RSIPAvailable": "0",
                "PPPEncryptionProtocol": "None", "PPPCompressionProtocol": "None",
                "PPPAuthenticationProtocol": "PAP", "RemoteIPAddress": "", "MaxMRUSize": "1492",
                "DNSEnabled": "1", "DNSOverrideAllowed": "0", "DNSServers": "",
                "MACAddressOverride": "0", "TransportType": "PPPoE", "PPPoEACName": "",
                "PPPoEServiceName": "", "ConnectionTrigger": "AlwaysOn", "RouteProtocolRx": "Off",
                "PPPLCPEcho": "30", "PPPLCPEchoRetry": "6", "ShapingRate": "-1",
                "ShapingBurstSize": "0", "PortMappingNumberOfEntries": "0",
                "PortTriggerNumberOfEntries": "0", "X_HW_IPv6MultiCastVLAN": "-1",
                "X_HW_LcpEchoReqCheck": "0", "X_HW_IdleDetectMode": "DetectBidirectionally",
            })
        else:
            common.update({
                "LastConnectionError": "ERROR_NONE", "AutoDisconnectTime": "0",
                "AddressingType": wan.get("addressing", "DHCP"), "DNSEnabled": "1",
                "DNSOverrideAllowed": "0", "DNSServers": "", "MaxMTUSize": "1500",
                "MACAddressOverride": "0", "ConnectionTrigger": "AlwaysOn",
                "RouteProtocolRx": "Off", "ShapingRate": "-1", "ShapingBurstSize": "0",
                "PortMappingNumberOfEntries": "0", "PortTriggerNumberOfEntries": "0",
                "X_HW_IPv6MultiCastVLAN": "-1", "X_HW_VenderClassID": "",
                "X_HW_ClientID": "", "X_HW_IPoEName": "", "X_HW_IPoEPassword": "",
            })
        for k, v in common.items():
            inst.set(k, v)

        container.set("NumberOfInstances", str(len(list(container.iter("WANConnectionDeviceInstance")))))
        wdi = self.root.find(".//WANDeviceInstance")
        if wdi is not None:
            wdi.set("WANConnectionNumberOfEntries",
                    str(len(list(self.root.iter("WANConnectionDeviceInstance")))))
        return new_id

    def apply_wan_recipe(self, wans):
        changes = []
        for wan in wans:
            if not wan.get("service"):
                continue
            existing = self._find_wan_by_service(wan["service"])
            if existing is not None:
                self._update_wan(existing, wan)
                changes.append("WAN {}: به‌روزرسانی شد (instance موجود)".format(wan["service"]))
            else:
                new_id = self._create_wan(wan)
                changes.append("WAN {}: ساخته شد (instance {})".format(wan["service"], new_id))
        return changes

    # ---------- WiFi ----------
    def has_wifi(self):
        return next(self.root.iter("WLANConfigurationInstance"), None) is not None

    def apply_wifi(self, bands):
        insts = list(self.root.iter("WLANConfigurationInstance"))
        if not insts:
            return 0, []
        applied = []
        for idx, inst in enumerate(insts[: len(bands)]):
            band = bands[idx]
            for attr in ("SSID", "SSIDsuffix"):
                if attr in inst.attrib:
                    inst.set(attr, band["ssid"])
            if "KeyPassphrase" in inst.attrib:
                inst.set("KeyPassphrase", band["pass"])
            if "BeaconType" in inst.attrib:
                inst.set("BeaconType", "11i")
            for psk in inst.iter("PreSharedKeyInstance"):
                if "PreSharedKey" in psk.attrib:
                    psk.set("PreSharedKey", band["pass"])
                if "KeyPassphrase" in psk.attrib:
                    psk.set("KeyPassphrase", band["pass"])
            applied.append(band)
        return len(applied), applied
