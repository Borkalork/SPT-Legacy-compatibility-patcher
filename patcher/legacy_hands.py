"""Evidence-only detection of old empty-base animation controllers."""
from ads_port import parse as parse_controller

def legacy_hands_controller(a):
    """Prove the original controller has a dummy Base Layer and real Hands at 1.
    Require one embedded controller, exact names and a real IDLE state.
    Do not rewrite, reorder or copy any animation content.
    """
    controllers=[o for o in a.objects if o.cls==91]
    if len(controllers)!=1:return None
    try:
        o=controllers[0];v,_=parse_controller(a,o);c=v["m_Controller"]
        tos={x["#155"]:x["#778"] for x in v["m_TOS"]}
        if len(tos)!=len(v["m_TOS"]):return None
        layers=c["m_LayerArray"];machines=c["m_StateMachineArray"]
        if len(layers)<2 or [tos.get(x["m_Binding"]) for x in layers[:2]]!=["Base Layer","Hands"]:return None
        if any(l.get("m_StateMachineSynchronizedLayerIndex")!=0 for l in layers[:2]):return None
        first,second=[machines[l["m_StateMachineIndex"]] for l in layers[:2]]
        if first["m_StateConstantArray"] or first["m_AnyStateTransitionConstantArray"]:return None
        # Unity may serialize two empty entry/exit selectors even in an empty layer.
        for selector in first["m_SelectorStateConstantArray"]:
            if selector["m_FullPathID"]!=layers[0]["m_Binding"]:return None
            if any(t["m_ConditionConstantArray"] or t["m_Destination"] not in (0xffffffff,30000) for t in selector["m_TransitionConstantArray"]):return None
        hands=second["m_StateConstantArray"]
        if not any(tos.get(st["m_NameID"])=="IDLE" and tos.get(st["m_FullPathID"])=="Hands.IDLE" for st in hands):return None
        name=a.name(o)
        if name and len(name)<=200 and not any(x in name for x in "\r\n\t"):return name
    except (ValueError,IndexError,KeyError,TypeError,AttributeError):return None
    return None

