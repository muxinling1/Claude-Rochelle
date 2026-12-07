local player = GetListenServerHost();
if (player == null) return;
local wrist = player.GetBoneOrigin(player.LookupBone("ValveBiped.Bip01_L_Hand"));
local camera = Entities.FindByName(null, "claude_hand_camera");
if (camera == null) {
    camera = SpawnEntityFromTable("point_viewcontrol", {
        targetname = "claude_hand_camera",
        spawnflags = 8,
        wait = 15,
        fov = 65
    });
}
if (camera != null) {
    camera.SetOrigin(wrist + Vector(-22.0, 19.0, 9.0));
    camera.SetAngles(QAngle(17.2, -40.8, 0.0));
    printl(format("CLAUDE_CUFF_CAMERA %.2f %.2f %.2f", wrist.x, wrist.y, wrist.z));
}
