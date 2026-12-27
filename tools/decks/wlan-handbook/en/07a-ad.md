# Chapter 7-2: AD does not speak RADIUS. Put a decision-maker in between to connect them

![AD integration flow: the decision-maker queries AD](images/ad-1.svg)

*Figure: AD integration flow: the decision-maker queries AD*

If you manage your company's users in Active Directory (AD), you will want to use the same IDs and groups for wireless 802.1X too. However, **AD does not speak RADIUS**. You put a **RADIUS server** (the decision-maker) between the APs or controller and AD, and the decision-maker asks AD "is this really the person?" and "which group are they in?". AD integration is the work of connecting this decision-maker to AD and deciding where each AD group goes. When it works, employees can join Wi-Fi with their company ID or their company PC's certificate, and when someone leaves the company and their AD account is disabled, they can no longer join Wi-Fi either.

### Choosing the decision-maker

| Decision-maker | How it connects to AD | Good for | Watch out for |
| --- | --- | --- | --- |
| **Windows NPS** | One of the Windows Server roles. Join it to the domain and register it in AD (it joins the RAS and IAS Servers group and can read users' dial-in settings) | You already have Windows Server and AD. You want to start without buying extra products | It can do authentication and return things like a VLAN per group, and that is all. Finer control, such as telling device types apart, is the job of ISE or ClearPass (general caution) |
| **Cisco ISE** | Create a "join point" and join it to AD. Import AD groups and use them as conditions in authorization rules | Combining with Catalyst 9800. You also want to bring wired 802.1X and guests together | ISE licensing and how to build redundancy are not checked in this handbook (not confirmed) |
| **HPE Aruba ClearPass** | Join the server to the AD domain (needed to check passwords for PEAP-MSCHAPv2), and register AD as an authentication source. Decide roles from AD groups | Combining with Aruba wireless. You also want to bring other vendors' devices together | Licensing is not checked in this handbook (not confirmed) |
| **Cloud authentication** ([Chapter 7](07-cauth.md)) | Meraki Access Manager: Entra ID only. Mist Access Assurance: LDAPS (Custom LDAP), or relay to an on-site RADIUS via Mist Edge Proxy. Aruba Central NAC: Entra ID, Google, Okta | You do not want to put servers on site | Whether it can see your on-site AD directly differs by product. Meraki reads as using on-site AD synced to Entra ID (inferred). Whether Aruba can connect directly to on-site AD is not in documents (not confirmed) |

> You can sync on-site AD users and groups to Entra ID with Microsoft Entra Connect Sync (its successor is Entra Cloud Sync). Even with a product whose cloud auth can only see Entra ID, this sync may let you use AD groups (inferred. This combination is not confirmed in each vendor's documents).

## Design: 6 things to decide

![6 things to decide in the design](images/ad-2.svg)

*Figure: 6 things to decide in the design*

Record the 6 items below as a table in the design document. Once ① and ③ are decided, the decision-maker and wireless settings follow almost mechanically.

### ① Auth method: make certificates the first choice

| Method | What the client presents | How AD is involved | Watch out for |
| --- | --- | --- | --- |
| **EAP-TLS** | Device or user certificate | Finds the AD user or device by the certificate's name and reads its groups (ISE can get groups and attributes with EAP-TLS too) | You need a way to hand out certificates (AD CS auto-enrollment or MDM). Microsoft recommends moving from password methods to this |
| **PEAP-MSCHAPv2** | AD ID and password | The decision-maker checks the password with AD. ClearPass uses NTLM, so domain join is required | On Windows 11 22H2 and later, Credential Guard is on by default and automatic sign-in (SSO) does not work (see the note below). Always turn on "Verify the server's certificate" on clients |
| **EAP-TTLS/PAP** | ID and password | The method cloud auth uses when it queries the identity provider | With Mist, clients cannot get in with this method when the cloud is unreachable ([Chapter 7](07-cauth.md)) |

> **Windows 11 and PEAP-MSCHAPv2**: According to Microsoft's documents, on Windows 11 22H2 and later and Windows Server 2025, Credential Guard is on by default on PCs that meet the requirements (Enterprise, Education and some Pro). When it is on, password-based 802.1X cannot sign in automatically, and users are asked to type their password each time they sign in to Windows. Microsoft recommends moving to certificate methods such as PEAP-TLS or EAP-TLS. For a new design, it is safer to assume EAP-TLS and use PEAP-MSCHAPv2 only during migration.

### ② Who to verify: user, device, or both

| What to verify | When it connects | Example AD groups | Good for |
| --- | --- | --- | --- |
| **User** | After signing in to Windows | Groups per department | Personal smartphones, PCs that are not shared |
| **Device (computer)** | From the sign-in screen | Domain Computers, etc. | Company PCs. You want GPOs or logon scripts to run before sign-in |
| **Both** | Joins as the device, then joins again as the user | Both device and user | You want to let people in only when a company person signs in to a company PC. ISE can do this with Machine Access Restrictions (MAR), ClearPass with the [Machine Authenticated] condition |

### ③ Mapping table of AD groups to VLANs

![Deciding the VLAN from the AD group (example)](images/ad-3.svg)

*Figure: Deciding the VLAN from the AD group (example)*

Create security groups for wireless in AD, and for each group decide "allow, and which VLAN to put them in". The decision-maker returns the VLAN number in a RADIUS attribute, and the wireless side receives it and overrides the SSID's VLAN. Set people who are not in any group to be rejected.

| Product | Setting on the receiving side | What was confirmed in documents |
| --- | --- | --- |
| **Catalyst 9800** | Turn on "Allow AAA Override" under Advanced in the policy profile | The returned VLAN must also exist on the WLC. The policy profile's default VLAN can be a placeholder |
| **Meraki** | Override the SSID's VLAN with Tunnel-Private-Group-ID. To apply a group policy, return its name with Filter-Id, Airespace-ACL-Name, etc. | The returned name must match the group policy name in the Dashboard |
| **Mist** | Turn on dynamic VLAN in the WLAN, and receive it with Tunnel-Private-Group-ID or Airespace-Interface-Name | Allow that VLAN on the switch the AP connects to |
| **Aruba (AOS 10)** | Return a role from ClearPass with Aruba-User-Role, and link roles to VLANs in the WLAN settings | HPE's design example uses this form (returns a role, not a VLAN). Role names must match, including upper and lower case |

> Watch the group type too. ISE can read universal, global and built-in groups. Domain local is not listed. NPS can use domain local groups as conditions too. So that changing the decision-maker later causes no trouble, it is safest to create them as global or universal (inferred).

### ④ Where to put the decision-maker, and how many

- **Use 2 or more RADIUS servers**, and register both on the wireless side. With only 1, everyone is locked out the moment it stops (general caution).
- **Check that there are multiple AD domain controllers (DCs) too**. ISE requires that at least 1 global catalog of the joined domain is running and reachable. HPE's documents say to join ClearPass to the nearest DC.
- **Windows Server 2025 DCs**: Cisco's documents say the DC needs update KB5068861 (or later) before you join ISE. Windows Server 2025 refuses password change requests, so password change is off by default in ISE.
- **Certificates**: If the RADIUS server's certificate expires, everyone stops. Put its expiry date in the table in [Chapter 22](22-cert.md).

### ⑤ The path: ports, time, DNS

| Segment | Traffic | Ports |
| --- | --- | --- |
| **Wireless side → decision-maker** | RADIUS authentication and accounting | UDP 1812 and 1813 (NPS also accepts 1645 and 1646). If the numbers on the two sides do not match, no one can connect |
| **Decision-maker → DC** (from ISE documents) | DNS, Kerberos, LDAP, global catalog, MSRPC, time sync | 53, 88, 389, 3268, 445, 123 |

| Product | What to register on the decision-maker as a RADIUS client |
| --- | --- |
| **Catalyst 9800 (central)** | The WLC. The RADIUS servers are registered on the WLC |
| **Meraki** | The LAN-side IP of each AP. If the APs have their own VLAN and subnet, you may register the whole subnet |
| **Mist** | The APs. Juniper's example registers the range of the APs' subnet as one client |
| **Aruba (AOS 10)** | The APs' IPs (in a Campus setup, put the AP's IP as the NAS IP). With Dynamic RADIUS Proxy, you can gather the source into a fixed IP |

Sync time and DNS before joining. ClearPass allows up to 5 minutes of clock difference with the DC. ISE also requires that time is synced with the DC by NTP, and that DNS can answer the SRV records used to find DCs and global catalogs.

## Implementation: the order is the same for every product

1. **Prepare AD**: Create security groups for wireless, and put test users and devices in them. Prepare an account with permission to join computers to the domain, for joining the decision-maker.
2. **Join the decision-maker to AD**: First sync time (NTP) and DNS, then join.
3. **Register the wireless side as a RADIUS client**: In Microsoft's documents, the shared secret is a random string of 22 or more characters that mixes upper case, lower case, numbers and symbols. It must match exactly on the decision-maker and the wireless side.
4. **Create policies**: For each AD group, create a rule that allows and returns a VLAN (or role). If none matches, reject.
5. **Set up the SSID on the wireless side**: Use WPA2 or WPA3 Enterprise, register 2 RADIUS servers, and turn on VLAN override.
6. **Push settings to clients**: For Windows, you can push the SSID and auth method with the GPO "Wireless Network (IEEE 802.11) Policies". Turn on "Verify the server's certificate" and select the trusted root CA.
7. **Test**: Check the items in the test table below in order.

### Steps by decision-maker

| Step | Windows NPS | Cisco ISE | Aruba ClearPass |
| --- | --- | --- | --- |
| **Join AD** | Join the server to the domain, then in the NPS console right-click NPS (Local) and choose Register Server in Active Directory | In Administration > Identity Management > External Identity Sources > Active Directory, click Add, select the nodes to join, and Join | In Server Configuration, select the server and choose Join AD Domain. Enter the DC's FQDN and the join account |
| **Make groups usable** | Add the groups to the network policy condition "Windows Groups" (you can also set them in the 802.1X configuration wizard) | Import them with Select Groups From Directory on the Groups tab (up to 500 at a time) | Register AD as an authentication source, and in role mapping assign a role when Groups matches |
| **Return the result** | Add RADIUS attributes (the 3 VLAN attributes) in the network policy settings | Return the VLAN in an authorization profile, and use ExternalGroups as the condition in the authorization rule | Return Aruba-User-Role, etc. in an Enforcement Profile, and link it to conditions in the enforcement policy |
| **Device auth** | Create a policy with Domain Computers as the condition | Set machine authentication and MAR in the join point's Advanced Settings | Put [Machine Authenticated] in the role condition |

> The menu names in the table are as they appear in each vendor's English documents. The steps to register the wireless side as a "network device" in ISE and ClearPass were not checked in the documents used here (general practice).

### Wireless-side settings

| Product | Where to set it |
| --- | --- |
| **Catalyst 9800** | In Configuration > Security > AAA, create the RADIUS servers, server group and authentication method list. Set the WLAN to 802.1X, select the method list, and turn on Allow AAA Override in the policy profile |
| **Meraki** | In Wireless > Configure > Access control, set the SSID to Enterprise with my RADIUS server, and enter the server IP, port 1812 and shared secret. When you add a RADIUS server, clients on that SSID are disconnected once. Use the RADIUS test on the page to check it is reachable from all APs (Meraki's documents say this test always fails with EAP-TLS) |
| **Mist** | Set the WLAN's authentication to 802.1X, register the RADIUS servers, and if you use dynamic VLAN, add those VLANs |
| **Aruba (AOS 10)** | In Central, register the authentication server (RADIUS) and assign it to the WLAN. For Campus APs, put the AP's IP as the NAS IP |

### What to test

| Test | Where to look | Pass criteria |
| --- | --- | --- |
| **Connect with a test user for each group** | The decision-maker's logs, and the client list on the wireless side (on 9800, `show wireless client summary detail`) | Lands in the planned VLAN |
| **A user not in any group** | The decision-maker's logs | Rejected |
| **Disable the account in AD** | The decision-maker's logs | Rejected from the next connection |
| **Company PC before sign-in** (when using device auth) | The sign-in screen | Already connected at this point |
| **Stop 1 RADIUS server** | Wireless side | Auth continues on the other one |
| **Stop 1 DC** | Decision-maker | Auth continues on another DC |

The usual places to check the decision-maker's logs are the Event Viewer security log for NPS (6272 for allowed, 6273 for denied), Live Logs for ISE, and Access Tracker for ClearPass (general practice. Not checked in the documents used here).

> **Common first stumbling points** (general caution): clock difference between the decision-maker and the DC, a mistyped shared secret, a returned VLAN that does not exist on the WLC or switch, policy order (an upper rule matches first), and clients not trusting the RADIUS server's certificate. As Microsoft's documents describe, if you join a new PC to the domain over wired without 802.1X, it gets the GPOs and CA certificate right away.

---

[← Previous](07-cauth.md) | [Contents](README.md) | [Next →](08-roam.md)
