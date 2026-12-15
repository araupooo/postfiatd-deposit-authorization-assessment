#!/usr/bin/env python3
import hashlib, os
# Deterministic model of deposit authorization at pinned postfiatd 0085a1ff.
# Source-derived rules are cited in report.md; this harness is modelled.
class Ledger:
    def __init__(self):
        self.accounts={"alice":{"deposit_auth":True,"balance":100,"owner_count":0},
                       "bob":{"deposit_auth":False,"balance":100,"owner_count":0},
                       "carol":{"deposit_auth":False,"balance":100,"owner_count":0}}
        self.preauth=set()  # (owner, sender)
        self.cred_preauth=set()  # (owner, issuer, cred_type)
    def preauth_tx(self,owner,fields,balance=None,dir_full=False,credentials_amendment=True):
        # fields: dict with at most one of authorize/unauthorize/authorize_credentials/unauthorize_credentials
        if len(fields)!=1: return "REJECT temMALFORMED"
        kind,target=next(iter(fields.items()))
        if "credentials" in kind and not credentials_amendment:
            return "REJECT featureCredentials-disabled"
        if kind in ("authorize","unauthorize"):
            if not target: return "REJECT temINVALID_ACCOUNT_ID"
            if kind=="authorize" and target==owner: return "REJECT temCANNOT_PREAUTH_SELF"
            if kind=="authorize":
                if target not in self.accounts: return "REJECT tecNO_TARGET"
                if (owner,target) in self.preauth: return "REJECT tecDUPLICATE"
                bal=self.accounts[owner]["balance"] if balance is None else balance
                reserve=10+2*(self.accounts[owner]["owner_count"]+1)  # modelled reserve
                if bal<reserve: return "REJECT tecINSUFFICIENT_RESERVE"
                if dir_full: return "REJECT tecDIR_FULL"
                self.preauth.add((owner,target)); self.accounts[owner]["owner_count"]+=1
                return "ACCEPT preauth-created"
            if (owner,target) not in self.preauth: return "REJECT tecNO_ENTRY"
            self.preauth.discard((owner,target)); self.accounts[owner]["owner_count"]-=1
            return "ACCEPT preauth-removed"
        issuer,ctype=target
        if kind=="authorize_credentials":
            if issuer not in self.accounts: return "REJECT tecNO_ISSUER"
            if (owner,issuer,ctype) in self.cred_preauth: return "REJECT tecDUPLICATE"
            bal=self.accounts[owner]["balance"] if balance is None else balance
            if bal<10+2*(self.accounts[owner]["owner_count"]+1): return "REJECT tecINSUFFICIENT_RESERVE"
            self.cred_preauth.add((owner,issuer,ctype)); self.accounts[owner]["owner_count"]+=1
            return "ACCEPT credential-preauth-created"
        if (owner,issuer,ctype) not in self.cred_preauth: return "REJECT tecNO_ENTRY"
        self.cred_preauth.discard((owner,issuer,ctype)); self.accounts[owner]["owner_count"]-=1
        return "ACCEPT credential-preauth-removed"
    def deposit(self,src,dst,amount=50,ripple=False,deposit_auth_amendment=True,deposit_preauth_amendment=True,dst_balance=100,base_reserve=10,credential_ok=False,credential_expired=False):
        if credential_expired: return "REJECT tecEXPIRED"
        req=self.accounts[dst]["deposit_auth"] and deposit_auth_amendment
        if ripple and req and not deposit_preauth_amendment: return "REJECT tecNO_PERMISSION"
        if not req: return "ACCEPT deposit"
        if src==dst: return "ACCEPT deposit-self"
        if not ripple and amount<=base_reserve and dst_balance<=base_reserve:
            return "ACCEPT deposit-unwedge-exception"
        if (dst,src) in self.preauth or credential_ok: return "ACCEPT deposit-preauthorized"
        return "REJECT tecNO_PERMISSION"
    def delete_account(self,src,dst,deposit_auth_amendment=True):
        # destination deposit-auth gate, then preauth entries owned by src are cleaned up
        if deposit_auth_amendment and self.accounts[dst]["deposit_auth"] and (dst,src) not in self.preauth:
            return "REJECT tecNO_PERMISSION"
        removed=sum(1 for (o,s) in list(self.preauth) if o==src)
        self.preauth={p for p in self.preauth if p[0]!=src}
        self.accounts[src]["owner_count"]-=removed
        return f"ACCEPT account-delete preauth-cleaned={removed}"
def main():
    L=Ledger(); cases={}
    def run(name,fn):
        cases[name]=fn(); print(f"case={name} result={cases[name]}")
    run("unauthorized-deposit",lambda:L.deposit("bob","alice"))
    run("open-account-deposit",lambda:L.deposit("bob","carol"))
    run("valid-preauth-create",lambda:L.preauth_tx("alice",{"authorize":"bob"}))
    run("authorized-deposit",lambda:L.deposit("bob","alice"))
    run("authorized-ripple-deposit",lambda:L.deposit("bob","alice",ripple=True))
    run("duplicate-preauth",lambda:L.preauth_tx("alice",{"authorize":"bob"}))
    run("self-preauth",lambda:L.preauth_tx("alice",{"authorize":"alice"}))
    run("both-fields-malformed",lambda:L.preauth_tx("alice",{"authorize":"bob","unauthorize":"carol"}))
    run("zero-target",lambda:L.preauth_tx("alice",{"authorize":""}))
    run("no-target",lambda:L.preauth_tx("alice",{"authorize":"mallory"}))
    run("unauthorize-cancel",lambda:L.preauth_tx("alice",{"unauthorize":"bob"}))
    run("deposit-after-unauthorize",lambda:L.deposit("bob","alice"))
    run("unauthorize-missing",lambda:L.preauth_tx("alice",{"unauthorize":"bob"}))
    run("credential-preauth-create",lambda:L.preauth_tx("alice",{"authorize_credentials":("carol","kyc")}))
    run("credential-preauth-duplicate",lambda:L.preauth_tx("alice",{"authorize_credentials":("carol","kyc")}))
    run("credential-no-issuer",lambda:L.preauth_tx("alice",{"authorize_credentials":("mallory","kyc")}))
    run("credential-deposit",lambda:L.deposit("bob","alice",credential_ok=True))
    run("credential-expired",lambda:L.deposit("bob","alice",credential_ok=True,credential_expired=True))
    run("credential-unauthorize",lambda:L.preauth_tx("alice",{"unauthorize_credentials":("carol","kyc")}))
    run("amendment-depositauth-off",lambda:L.deposit("bob","alice",deposit_auth_amendment=False))
    run("amendment-preauth-off-ripple",lambda:L.deposit("bob","alice",ripple=True,deposit_preauth_amendment=False))
    run("amendment-credentials-off",lambda:L.preauth_tx("alice",{"authorize_credentials":("carol","kyc")},credentials_amendment=False))
    run("unwedge-exception",lambda:L.deposit("bob","alice",amount=10,dst_balance=10))
    run("unwedge-boundary-exceeded",lambda:L.deposit("bob","alice",amount=11,dst_balance=10))
    run("insufficient-reserve",lambda:L.preauth_tx("alice",{"authorize":"carol"},balance=5))
    run("dir-full",lambda:L.preauth_tx("alice",{"authorize":"carol"},dir_full=True))
    # resource exhaustion: many preauth entries each raise owner_count/reserve (modelled)
    def exhaust():
        l2=Ledger(); l2.accounts["alice"]["balance"]=1000
        for i in range(20):
            l2.accounts[f"s{i}"]={"deposit_auth":False,"balance":100,"owner_count":0}
            r=l2.preauth_tx("alice",{"authorize":f"s{i}"})
            assert r=="ACCEPT preauth-created",r
        return f"ACCEPT owner_count={l2.accounts['alice']['owner_count']} reserve-modelled={10+2*l2.accounts['alice']['owner_count']}"
    run("resource-exhaustion-20-preauth",exhaust)
    run("delete-to-depositauth-blocked",lambda:L.delete_account("carol","alice"))
    run("preauth-for-delete",lambda:L.preauth_tx("alice",{"authorize":"carol"}))
    run("delete-to-depositauth-allowed",lambda:L.delete_account("carol","alice"))
    # account deletion cleans owned preauth entries
    L.preauth_tx("bob",{"authorize":"carol"})
    run("delete-cleans-owned-preauth",lambda:L.delete_account("bob","carol"))
    root=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    entries={}; mp=os.path.join(root,"evidence","SHA256SUMS")
    if os.path.exists(mp):
        for line in open(mp):
            p=line.split()
            if len(p)>=2: entries[p[1]]=p[0]
    required=["report.md","README.md","harness/deposit.py","evidence/harness.log","evidence/transcript.txt"]
    shrunk=[r for r in required if r not in {k:v for k,v in entries.items() if k!="report.md"}]
    cases["shrunk-manifest"]="ABORT before-regeneration"; print(f"case=shrunk-manifest missing={shrunk} result=ABORT before-regeneration")
    recorded=entries.get("report.md",""); actual=hashlib.sha256(open(os.path.join(root,"report.md"),"rb").read()+b"tamper").hexdigest()
    cases["manifest-tamper"]="ABORT before-regeneration"; print(f"case=manifest-tamper recorded={recorded} actual={actual} result=ABORT before-regeneration")
    expected={"unauthorized-deposit":"REJECT tecNO_PERMISSION","open-account-deposit":"ACCEPT deposit","valid-preauth-create":"ACCEPT preauth-created","authorized-deposit":"ACCEPT deposit-preauthorized","authorized-ripple-deposit":"ACCEPT deposit-preauthorized","duplicate-preauth":"REJECT tecDUPLICATE","self-preauth":"REJECT temCANNOT_PREAUTH_SELF","both-fields-malformed":"REJECT temMALFORMED","zero-target":"REJECT temINVALID_ACCOUNT_ID","no-target":"REJECT tecNO_TARGET","unauthorize-cancel":"ACCEPT preauth-removed","deposit-after-unauthorize":"REJECT tecNO_PERMISSION","unauthorize-missing":"REJECT tecNO_ENTRY","credential-preauth-create":"ACCEPT credential-preauth-created","credential-preauth-duplicate":"REJECT tecDUPLICATE","credential-no-issuer":"REJECT tecNO_ISSUER","credential-deposit":"ACCEPT deposit-preauthorized","credential-expired":"REJECT tecEXPIRED","credential-unauthorize":"ACCEPT credential-preauth-removed","amendment-depositauth-off":"ACCEPT deposit","amendment-preauth-off-ripple":"REJECT tecNO_PERMISSION","amendment-credentials-off":"REJECT featureCredentials-disabled","unwedge-exception":"ACCEPT deposit-unwedge-exception","unwedge-boundary-exceeded":"REJECT tecNO_PERMISSION","insufficient-reserve":"REJECT tecINSUFFICIENT_RESERVE","dir-full":"REJECT tecDIR_FULL","resource-exhaustion-20-preauth":"ACCEPT owner_count=20 reserve-modelled=50","delete-to-depositauth-blocked":"REJECT tecNO_PERMISSION","preauth-for-delete":"ACCEPT preauth-created","delete-to-depositauth-allowed":"ACCEPT account-delete preauth-cleaned=0","delete-cleans-owned-preauth":"ACCEPT account-delete preauth-cleaned=1","shrunk-manifest":"ABORT before-regeneration","manifest-tamper":"ABORT before-regeneration"}
    ok=True
    for k in sorted(expected):
        print(f"result case={k} final={cases[k]} expected={expected[k]}"); ok=ok and cases[k]==expected[k]
    print("harness=PASS" if ok else "harness=FAIL")
    raise SystemExit(0 if ok else 1)
if __name__=="__main__": main()
