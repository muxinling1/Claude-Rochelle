from refine import *
def compile_trial(rig,skin):
    OUT.parent.mkdir(exist_ok=True)
    folder=HERE/"compile"
    folder.mkdir(exist_ok=True)
    qc="v_arms_producer_new.qc"
    shutil.copy2(MAT/"compile"/qc,folder/qc)
    compiler.SMD="claude_continuous.smd"
    compiler.OUT=folder
    jacket=bpy.data.objects["jacket"]
    compiler.export_smd(rig,{"view_hands":(skin,get_weights(skin)), "jacket":(jacket,get_weights(jacket))})
    original=(BASE.parent/"compile"/compiler.SMD).read_text(encoding="ascii")
    current=(folder/compiler.SMD).read_text(encoding="ascii")
    assert current.split("triangles")[0]==original.split("triangles")[0]
    assert current.split("\njacket\n",1)[0]==original.split("\njacket\n",1)[0]
    with TemporaryDirectory(dir=HERE) as tmp:
        stage=Path(tmp)
        before={}
        changed={"models/"+compiler.MODEL+ext for ext in compiler.EXTENSIONS}
        for n,c,pre,f,o,s in compiler.entries(BASE):
            before[n]=c
            if n in changed:
                continue
            with f.open("rb") as stream:
                stream.seek(o)
                data=pre+stream.read(s)
            assert zlib.crc32(data)==c
            dst=stage/n
            dst.parent.mkdir(parents=True,exist_ok=True)
            dst.write_bytes(data)
        compiler.valve_compile(folder/qc,compiler.GAME,model=compiler.MODEL,companions=compiler.EXTENSIONS,source_dir=folder,staging_dir=stage)
        compiler.remove_compiler_provenance(stage/"models"/(compiler.MODEL+".mdl"))
        compiler.pack_v1(stage,list(before),OUT)
        after={n:c for n,c,*_ in compiler.entries(OUT)}
        assert {n for n in before if before[n]!=after[n]}==changed
        return compiler.verify_vpk(OUT,{"vpk_entry_crc32":{n:f"{c:08x}" for n,c in after.items()}},approved=True)




