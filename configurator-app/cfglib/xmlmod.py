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

        # v0.10.0 fix — recipe_from_profile produces the CANONICAL driver keys
        # (acs_enable/acs_url/acs_user/acs_pass/inform_interval, like the PHP
        # driver), but this method historically read the short names, so the
        # whole TR-069 group was silently skipped. Accept BOTH spellings.
        _alias = {
            "enable": "acs_enable", "url": "acs_url", "user": "acs_user",
            "pass": "acs_pass", "interval": "inform_interval",
        }
        def _get(key):
            for k in (key, _alias.get(key)):
                if k is not None and k in p:
                    return p[k]
            return None
        def _has(key):
            return any(k is not None and k in p for k in (key, _alias.get(key)))

        def set_attr(name, value):
            if value is None or name not in ms.attrib:
                return
            old = ms.get(name)
            ms.set(name, str(value))
            shown = str(value)[:40] + "…" if len(str(value)) > 40 else str(value)
            changes.append("TR-069: {} → {}".format(name, shown))

        set_attr("EnableCWMP", "1" if _get("enable") else ("0" if _has("enable") else None))
        set_attr("URL", _get("url"))
        set_attr("Username", _get("user"))
        set_attr("Password", _get("pass") or None)
        set_attr("ConnectionRequestUsername", _get("cr_user"))
        set_attr("ConnectionRequestPassword", _get("cr_pass") or None)
        if _get("interval"):
            set_attr("PeriodicInformEnable", "1")
            set_attr("PeriodicInformInterval", str(int(_get("interval"))))
        if _has("inform_time"):
            set_attr("PeriodicInformTime", str(_get("inform_time") or ""))
        if _get("dscp") is not None:
            set_attr("X_HW_DSCP", str(int(_get("dscp"))))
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
                        # Yara extended fields
                        "ex_service": inst.get("X_HW_ExServiceList", ""),
                        "mru": inst.get("MaxMRUSize", ""),
                        "mtu": inst.get("MaxMTUSize", ""),
                        "dot1p_policy": inst.get("X_HW_PriPolicy", ""),
                        "nat_type": inst.get("X_HW_NatType", ""),
                        "lcp": inst.get("X_HW_LcpEchoReqCheck", ""),
                        "dns_override": inst.get("DNSOverrideAllowed", ""),
                        "mcast_vlan": inst.get("X_HW_MultiCastVLAN", ""),
                        "bind_all": inst.get("X_HW_ConnectionControl", ""),
                        "addressing": inst.get("AddressingType", ""),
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
        # v0.10.0 — batch mode: 'partial' rows only touch the fields the row
        # actually defines; everything else keeps the modem's current value.
        partial = bool(wan.get("partial"))
        def _always(key):
            return not partial or key in wan
        tag = "WANPPPConnectionInstance" if is_ppp else "WANIPConnectionInstance"
        inst = cdev.find(".//{}".format(tag))
        if inst is None:
            nodes = cdev.find(".//WANPPPConnectionInstance")
            inst = nodes if nodes is not None else cdev.find(".//WANIPConnectionInstance")
            is_ppp = inst.tag.endswith("PPPConnectionInstance")
        self._set_attrs(inst, {
            "Enable": ("1" if wan.get("enabled") else "0") if _always("enabled") else None,
            "ConnectionType": "IP_Routed" if _always("__ct") else None,
            "NATEnabled": ("1" if wan.get("nat") else "0") if _always("nat") else None,
            "X_HW_SERVICELIST": wan["service"].upper() if _always("__svc") else None,
            "X_HW_VLAN": wan.get("vlan"),
            "X_HW_PRI": wan.get("pri"),
            "X_HW_BindPhyPortInfo": wan.get("bind"),
            "X_HW_TR069FLAG": ("1" if wan["service"].upper() == "TR069" else "0") if _always("__svc") else None,
            # --- Yara extended fields ---
            "X_HW_ExServiceList": str(wan["ex_service"]).upper() if wan.get("ex_service") is not None else None,
            "X_HW_VLANMode": "2" if wan.get("vlan_enable") else ("0" if "vlan_enable" in wan else None),
            "X_HW_PriPolicy": str(wan["dot1p_policy"]) if wan.get("dot1p_policy") else None,
            "X_HW_LcpEchoReqCheck": "1" if wan.get("lcp") else ("0" if "lcp" in wan else None),
            "X_HW_ConnectionControl": "4294967295" if wan.get("bind_all") else ("0" if "bind_all" in wan else None),
            "X_HW_NatType": str(wan["nat_type"]) if str(wan.get("nat_type", "")) != "" else None,
            "DNSOverrideAllowed": "1" if wan.get("dns_override") else ("0" if "dns_override" in wan else None),
            "X_HW_MultiCastVLAN": ("4294967295" if str(wan.get("mcast_vlan", "")) == "" else str(wan["mcast_vlan"])) if "mcast_vlan" in wan else None,
            "X_HW_IPMode": self._ip_mode(wan.get("protocol"), "mode") if "protocol" in wan else None,
            "X_HW_IPv4Enable": self._ip_mode(wan.get("protocol"), "v4") if "protocol" in wan else None,
            "X_HW_IPv6Enable": self._ip_mode(wan.get("protocol"), "v6") if "protocol" in wan else None,
            "X_HW_VenderClassID": str(wan.get("vendor_id", "")) if (not is_ppp and "vendor_id" in wan) else None,
            "X_HW_ClientID": str(wan.get("user_id", "")) if (not is_ppp and "user_id" in wan) else None,
        })
        if is_ppp:
            self._set_attrs(inst, {
                "Username": wan.get("ppp_user") or None,
                "Password": wan.get("ppp_pass") or None,
                "TransportType": "PPPoE",
                "MaxMRUSize": str(wan["mru"]) if str(wan.get("mru", "")) != "" else None,
            })
        else:
            self._set_attrs(inst, {
                "AddressingType": wan.get("addressing", "DHCP"),
                "MaxMTUSize": str(wan["mtu"]) if str(wan.get("mtu", "")) != "" else None,
            })

    @staticmethod
    def _ip_mode(protocol, what):
        """Map recipe protocol to device values (X_HW_IPMode/IPv4Enable/IPv6Enable)."""
        table = {
            "ipv4": {"mode": "0", "v4": "1", "v6": "0"},
            "ipv6": {"mode": "1", "v4": "0", "v6": "1"},
            "dual": {"mode": "2", "v4": "1", "v6": "1"},
        }
        return table.get(str(protocol or "").lower(), {}).get(what)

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

        # Apply the recipe values on the Yara extended fields (on top of the default template).
        if "ex_service" in wan:
            common["X_HW_ExServiceList"] = str(wan["ex_service"]).upper()
        if "vlan_enable" in wan:
            common["X_HW_VLANMode"] = "2" if wan.get("vlan_enable") else "0"
        if wan.get("dot1p_policy"):
            common["X_HW_PriPolicy"] = str(wan["dot1p_policy"])
        if str(wan.get("dot1p", "")) != "":
            common["X_HW_PRI"] = str(wan["dot1p"])
        if "lcp" in wan:
            common["X_HW_LcpEchoReqCheck"] = "1" if wan.get("lcp") else "0"
        if "bind_all" in wan:
            common["X_HW_ConnectionControl"] = "4294967295" if wan.get("bind_all") else "0"
        if str(wan.get("nat_type", "")) != "":
            common["X_HW_NatType"] = str(wan["nat_type"])
        if "dns_override" in wan:
            common["DNSOverrideAllowed"] = "1" if wan.get("dns_override") else "0"
        if "mcast_vlan" in wan:
            common["X_HW_MultiCastVLAN"] = ("4294967295" if str(wan.get("mcast_vlan", "")) == ""
                                            else str(wan["mcast_vlan"]))
        if "protocol" in wan:
            common["X_HW_IPMode"] = self._ip_mode(wan.get("protocol"), "mode") or common["X_HW_IPMode"]
            common["X_HW_IPv4Enable"] = self._ip_mode(wan.get("protocol"), "v4") or common["X_HW_IPv4Enable"]
            common["X_HW_IPv6Enable"] = self._ip_mode(wan.get("protocol"), "v6") or common["X_HW_IPv6Enable"]
        if is_ppp and str(wan.get("mru", "")) != "":
            common["MaxMRUSize"] = str(wan["mru"])
        if not is_ppp:
            if str(wan.get("mtu", "")) != "":
                common["MaxMTUSize"] = str(wan["mtu"])
            common["X_HW_VenderClassID"] = str(wan.get("vendor_id", ""))
            common["X_HW_ClientID"] = str(wan.get("user_id", ""))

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
                changes.append("WAN {}: updated (existing instance{})".format(
                    wan["service"], ", partial" if wan.get("partial") else ""))
            elif wan.get("partial"):
                # batch rows never invent a new WAN from partial data — a
                # half-specified new WAN would come up with wrong VLAN/binding
                changes.append("WAN {}: NOT created (partial batch row — set at least the full profile once)".format(
                    wan["service"]))
            else:
                new_id = self._create_wan(wan)
                changes.append("WAN {}: created (instance {})".format(wan["service"], new_id))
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

    # ---------- v0.12.0 — full admin-panel groups (voice / lan / time / system) ----------
    @staticmethod
    def _real_instance(root, tag):
        """First REAL instance of a tag (skips the 4294967294 template node)."""
        for el in root.iter(tag):
            iid = el.get("InstanceID", "")
            if iid and iid != "4294967294":
                return el
        return None

    @classmethod
    def _real_line_instances(cls, root):
        """v0.16.0 — ALL real LineInstance elements, in document order.

        Ownership matters: the 4294967294 template VoiceProfileInstance also
        contains a LineInstance (its own InstanceID is '1', so checking the
        line alone is not enough) — lines under a template VPI are excluded
        by walking up the ancestors. Index 0 = TEL1, index 1 = TEL2 (two-POTS
        models such as the HG8245H)."""
        parent = {c: p for p in root.iter() for c in p}
        lines = []
        for el in root.iter("LineInstance"):
            iid = el.get("InstanceID", "")
            if not iid or iid == "4294967294":
                continue
            node = parent.get(el)
            templated = False
            while node is not None:
                if node.tag == "VoiceProfileInstance" and \
                        node.get("InstanceID", "") == "4294967294":
                    templated = True
                    break
                node = parent.get(node)
            if not templated:
                lines.append(el)
        return lines

    @staticmethod
    def _val(group, key, blank_is_none=True):
        """Group value → None when absent (untouched) or empty (keep current)."""
        if key not in group:
            return None
        s = str(group[key])
        if s == "" and blank_is_none:
            return None
        return s

    @staticmethod
    def _bval(group, key):
        """Bool-ish group value → '1'/'0' or None when absent/empty."""
        if key not in group or str(group[key]) == "":
            return None
        return "1" if str(group[key]) in ("1", "true", "True", "Enabled") else "0"

    @classmethod
    def _set_group_attrs(cls, el, group, spec, log, label):
        """Apply {attr: group_key} pairs defensively (only existing attributes)."""
        changed = []
        for attr, key in spec.items():
            v = cls._val(group, key)
            b = cls._bval(group, key) if v is None else None
            value = v if v is not None else b
            if value is None or attr not in el.attrib:
                continue
            el.set(attr, str(value))
            shown = str(value)[:40] + "…" if len(str(value)) > 40 else str(value)
            changed.append("{}: {} → {}".format(label, attr, shown))
        if changed:
            log.extend(changed)
        return changed

    def set_device_custom_info(self, text):
        """v0.22.0 — write the profile's Custom Info (default TPPTC from the
        Yara profile, editable per profile) onto the X_HW_ProductInfo node of
        the tree being applied. Empty text = leave the modem's value alone.
        Returns the change log (non-fatal when the node/attrs are absent)."""
        text = " ".join(str(text or "").split())
        changes = []
        if not text:
            return changes
        node = None
        for n in self.root.iter("X_HW_ProductInfo"):
            node = n
            break
        if node is None or "customInfo" not in node.attrib:
            changes.append("Device: Custom Info skipped — no X_HW_ProductInfo/customInfo on this tree")
            return changes
        if node.get("customInfo") == text:
            changes.append("Device: Custom Info already {} — nothing to change".format(text))
            return changes
        node.set("customInfo", text)
        if "customInfoDetail" in node.attrib:
            node.set("customInfoDetail", text.lower())
        changes.append("Device: Custom Info → {} (from the profile)".format(text))
        return changes

    def neutralize_captured_voice(self, v):
        """v0.21.0 — Yara-captured SIP defaults must not ride along (field
        report 2026-11-25: every Yara apply landed ProxyServer=10.123.101.84 /
        X_HW_SecondaryProxyServer=10.123.101.79 and an ENABLED SIP user line —
        the bundled baselines were live-captured from a Yara-service modem and
        the tree push replaces the whole config, so the capture's voice values
        became the "default"). Any voice key the profile does NOT set is
        forced to factory-neutral: both proxy addresses empty and user line 1
        disabled. An explicit profile value still wins (set_voice runs before
        this pass and only unset keys are touched here)."""
        v = dict(v or {})
        changes = []
        vpi = self._real_instance(self.root, "VoiceProfileInstance")
        if vpi is None:
            return changes
        sip = vpi.find("SIP")
        if sip is not None:
            for attr, key in (("ProxyServer", "proxy"),
                              ("X_HW_SecondaryProxyServer", "proxy2")):
                if str(v.get(key) or "") == "" and attr in sip.attrib \
                        and (sip.get(attr) or "") != "":
                    sip.set(attr, "")
                    changes.append("Voice: {} cleared — not set in the profile, "
                                   "the Yara-captured default was dropped".format(attr))
        line = self._real_instance(self.root, "LineInstance")
        if line is not None and str(v.get("enable") or "") == "":
            if "Enable" in line.attrib and line.get("Enable") not in ("Disabled", "0"):
                line.set("Enable", "Disabled")
                changes.append("Voice: line 1 Enable → Disabled — not set in the "
                               "profile, the captured Yara enable was dropped")
        return changes

    def set_voice(self, v):
        """Voice/SIP settings on VoiceProfileInstance/SIP + Line/SIP + RTP."""
        v = dict(v or {})
        changes = []
        vpi = self._real_instance(self.root, "VoiceProfileInstance")
        if vpi is None:
            return changes  # no voice block on this model — nothing to touch
        sip = vpi.find("SIP")
        if sip is not None:
            self._set_group_attrs(sip, v, {
                "ProxyServer": "proxy",
                "ProxyServerPort": "proxy_port",
                "ProxyServerTransport": "proxy_transport",
                "X_HW_SecondaryProxyServer": "proxy2",
                "X_HW_SecondaryProxyServerPort": "proxy2_port",
                "RegistrarServer": "registrar",
                "RegistrarServerPort": "registrar_port",
                "OutboundProxy": "outbound_proxy",
                "OutboundProxyPort": "outbound_proxy_port",
                "UserAgentDomain": "ua_domain",
                "RegistrationPeriod": "reg_period",
                "RegisterRetryInterval": "reg_retry",
                "DSCPMark": "dscp",
            }, changes, "Voice")
        line = self._real_instance(self.root, "LineInstance")
        if line is not None:
            if "enable" in v and str(v["enable"]) != "":
                if "Enable" in line.attrib:
                    line.set("Enable", "Enabled" if str(v["enable"]) in ("1", "true", "True") else "Disabled")
                    changes.append("Voice: line Enable → {}".format(line.get("Enable")))
            if "phone_number" in v and str(v["phone_number"]) != "" and "DirectoryNumber" in line.attrib:
                line.set("DirectoryNumber", str(v["phone_number"]))
                changes.append("Voice: DirectoryNumber → {}".format(line.get("DirectoryNumber")))
            lsip = line.find("SIP")
            if lsip is not None:
                self._set_group_attrs(lsip, v, {
                    "AuthUserName": "auth_user",
                    "AuthPassword": "auth_pass",
                    "URI": "uri",
                }, changes, "Voice")
            cf = line.find("CallingFeatures")
            if cf is not None:
                self._set_group_attrs(cf, v, {
                    "CallerIDEnable": "caller_id",
                    "CallWaitingEnable": "call_waiting",
                    "X_HW_HotlineEnable": "hotline_enable",
                }, changes, "Voice")
                if "hotline_number" in v and str(v["hotline_number"]) != "" and "X_HW_HotlineNumber" in cf.attrib:
                    cf.set("X_HW_HotlineNumber", str(v["hotline_number"]))
                    changes.append("Voice: X_HW_HotlineNumber → {}".format(cf.get("X_HW_HotlineNumber")))

        # v0.16.0 — second POTS port (TEL2): models with two phone ports
        # (HG8245H and friends) carry a second real LineInstance. Keys mirror
        # line 1 with a `2` suffix. Single-POTS models have one real line —
        # the block is skipped entirely, nothing is invented.
        lines = self._real_line_instances(self.root)
        if len(lines) > 1:
            line2 = lines[1]
            en2 = self._bval(v, "line2_enable")
            if en2 is not None and "Enable" in line2.attrib:
                line2.set("Enable", "Enabled" if en2 == "1" else "Disabled")
                changes.append("Voice TEL2: Enable → {}".format(line2.get("Enable")))
            if "phone_number2" in v and str(v["phone_number2"]) != "" and \
                    "DirectoryNumber" in line2.attrib:
                line2.set("DirectoryNumber", str(v["phone_number2"]))
                changes.append("Voice TEL2: DirectoryNumber → {}".format(line2.get("DirectoryNumber")))
            lsip2 = line2.find("SIP")
            if lsip2 is not None:
                self._set_group_attrs(lsip2, v, {
                    "AuthUserName": "auth_user2",
                    "AuthPassword": "auth_pass2",
                    "URI": "uri2",
                }, changes, "Voice TEL2")
            cf2 = line2.find("CallingFeatures")
            if cf2 is not None:
                self._set_group_attrs(cf2, v, {
                    "CallerIDEnable": "caller_id2",
                    "CallWaitingEnable": "call_waiting2",
                    "X_HW_HotlineEnable": "hotline_enable2",
                }, changes, "Voice TEL2")
                if "hotline_number2" in v and str(v["hotline_number2"]) != "" and \
                        "X_HW_HotlineNumber" in cf2.attrib:
                    cf2.set("X_HW_HotlineNumber", str(v["hotline_number2"]))
                    changes.append("Voice TEL2: X_HW_HotlineNumber → {}".format(cf2.get("X_HW_HotlineNumber")))
        rtp = next(vpi.iter("RTP"), None)
        if rtp is not None:
            self._set_group_attrs(rtp, v, {"DSCPMark": "rtp_dscp"}, changes, "Voice")
            ext = rtp.find("X_HW_Extend")
            if ext is not None:
                self._set_group_attrs(ext, v, {"DefaultCodec": "codec"}, changes, "Voice")
        self._set_group_attrs(vpi, v, {
            "DTMFMethod": "dtmf",
            "Region": "region",
            "DigitMap": "digitmap",
            "DigitMapEnable": "digitmap_enable",
        }, changes, "Voice")
        return changes

    def set_lan(self, l):
        """LAN IP + DHCP server settings."""
        l = dict(l or {})
        changes = []
        lhcm = self.root.find(".//LANHostConfigManagement")  # nested, no InstanceID
        if lhcm is not None:
            self._set_group_attrs(lhcm, l, {
                "DHCPServerEnable": "dhcp_enable",
                "MinAddress": "dhcp_min",
                "MaxAddress": "dhcp_max",
                "DHCPLeaseTime": "dhcp_lease",
                "DNSServers": "lan_dns",
                "DomainName": "lan_domain",
            }, changes, "LAN")
        ipif = self._real_instance(self.root, "IPInterfaceInstance")
        if ipif is not None:
            self._set_group_attrs(ipif, l, {
                "IPInterfaceIPAddress": "lan_ip",
                "IPInterfaceSubnetMask": "lan_mask",
            }, changes, "LAN")
        return changes

    def set_time(self, t):
        """NTP/time settings on the Time node."""
        t = dict(t or {})
        changes = []
        node = self.root.find("Time")
        if node is None:
            return changes
        self._set_group_attrs(node, t, {
            "Enable": "ntp_enable",
            "NTPServer1": "ntp_server1",
            "NTPServer2": "ntp_server2",
            "NTPServer3": "ntp_server3",
            "LocalTimeZone": "tz",
            "LocalTimeZoneName": "tz_name",
            "X_HW_SynInterval": "ntp_interval",
        }, changes, "Time")
        return changes

    def set_system(self, s):
        """System services: UPnP, telnet access, ALG toggles."""
        s = dict(s or {})
        changes = []
        upnp = self.root.find("X_HW_MainUPnP")
        if upnp is not None:
            self._set_group_attrs(upnp, s, {"Enable": "upnp_enable"}, changes, "System")
        tel = self.root.find("X_HW_CLITelnetAccess")
        if tel is not None:
            self._set_group_attrs(tel, s, {
                "Access": "telnet_enable",
                "TelnetPort": "telnet_port",
            }, changes, "System")
        alg = self.root.find("X_HW_ALG")
        if alg is not None:
            self._set_group_attrs(alg, s, {
                "SipEnable": "alg_sip",
                "H323Enable": "alg_h323",
                "RTSPEnable": "alg_rtsp",
                "FtpEnable": "alg_ftp",
                "L2TPEnable": "alg_l2tp",
                "IpSecEnable": "alg_ipsec",
                "PptpEnable": "alg_pptp",
                "TftpEnable": "alg_tftp",
            }, changes, "System")
        return changes
