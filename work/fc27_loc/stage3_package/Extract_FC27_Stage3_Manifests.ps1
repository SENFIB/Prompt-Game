#Requires -Version 5.1
<#
.SYNOPSIS
  Extracts exactly 984 bundle-manifest slices from local EA SPORTS FC 27 CAS archives.

.DESCRIPTION
  - Reads the embedded, verified slice table: (TOC file, bundle, chunk, archive, offset, stored size).
  - Locates the FC 27 Data folder (folder containing layout.toc and Win32) without editing the game:
      1) -DataRoot parameter, 2) FC27_DATA_ROOT env var, 3) script/current folder ancestors,
      4) Steam libraries discovered from the registry + libraryfolders.vdf (verified by layout.toc),
      5) a bounded scan of 'Games' and 'EA Games' folders at the root of fixed drives (verified by layout.toc),
      6) one manual prompt as fallback (paste only the Data folder path, drag the folder,
         or even paste a whole RUN_EXTRACT.bat command line - the path is extracted from it).
  - Parses and validates the local layout.toc (Frostbite native DB) and resolves
    chunk -> archive directory from it at runtime. Nothing is guessed.
  - Preflight: every archive must exist and every offset+size must fit inside its archive.
    If preflight fails, extraction does NOT start and no ZIP is produced.
  - Extraction: read-only access to CAS files; slices are written only to the output folder.
    A size mismatch deletes the partial slice, stops the run, and no ZIP is produced.
  - On full success (984/984 verified) writes CSV/TXT reports and FC27_Stage3_Manifests.zip.

  No game file is modified. No DLL or extra dependency is required (Windows PowerShell 5.1+).
  Optional: -PreflightOnly validates everything without extracting.
#>
param(
    [string]$DataRoot = '',
    [string]$OutputRoot = '',
    [switch]$PreflightOnly
)

$ErrorActionPreference = 'Stop'
$script:ExtractorVersion = '1.3'

# --------------------------------------------------------------------------------------------
# Embedded verified slice table (generated from the supplied TOC files; see README_FA.txt)
# --------------------------------------------------------------------------------------------
$script:SliceDataJson = @'
[
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/25telstarrush/overlay_25136/_parts/overlay_25136_bluecardwidget_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 780034140,
  "Size": 3368,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/careerrealavatarselection/careerrealavatarselection_screen_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 568072180,
  "Size": 84282,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/common/playerinformationbanner_content_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 776573225,
  "Size": 9537,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/kickoff/prematch/prefabs/kickoffprematch_teammanagement_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 541145011,
  "Size": 32903,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/avatarcustomizationhub/archetype/prefabs/archetype_typeslistitem_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 546685130,
  "Size": 2738,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/oneclicksbc/1csbc_challengerewardscreen_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 614033772,
  "Size": 110448,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/screens/mypro/inventorypanel_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 513825965,
  "Size": 534,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/ssf/playercalls/ssfplayercall_full_sb",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 433044409,
  "Size": 210,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/seriea/overlay_14013/overlay_14013_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 777545283,
  "Size": 14331,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_expandeditemviews/futtutorial_expandeditemviews_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 594371882,
  "Size": 122593,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/globalprefabs/overlayprefabs_ea/fctile_assets/fctile_variants/fctile_score_away_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 779105189,
  "Size": 8525,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/components/telstaruserscoredisplaymirrored_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 776003074,
  "Size": 4009,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/debug/item2d/assets/itemdebug_dynamicassetsdebugger_widget_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 620713900,
  "Size": 686,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/ssf/music/choi_loops/choi_loops_demo_audiodata_demo_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 433905112,
  "Size": 396,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tournamenttree/assets/confetti/tournamenttree_confetti_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 600552410,
  "Size": 9589,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/screens/worldmap/twmscreen/twmlegenditem_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 511401113,
  "Size": 13560,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/debug/debughome/futrimeecsplaygroundhomescreen_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 625559982,
  "Size": 12608,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/accessibility/accessibility_item/fc_accessibility_prefab_item_type_slidervariant_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 574668423,
  "Size": 18555,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/accessibility/accessibility_item/fc_accessibility_prefab_item_type_cyclevariant_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 574758103,
  "Size": 16912,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_onlinerivals/pages/sellscreen_pagespawner_onlinerivals_1_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 603836391,
  "Size": 10723,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/debug/item2d/assets/itemdebug_colordebug_row_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 620729303,
  "Size": 616,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/accessibility/fc_accessibility_prefab_screen_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 574120475,
  "Size": 91335,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/testdatabindings/ecsbindingstestprefab_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 536101233,
  "Size": 24330,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_newitems/futtutorial_newitems_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 587799388,
  "Size": 120799,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/credits/credits_assets/creditsrow_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 543959874,
  "Size": 812,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/screens/worldmap/infooverlay/activitystatusdata_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 512244656,
  "Size": 1299,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/25telstarrush/overlay_25015/overlay_25015_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 780119173,
  "Size": 16791,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/seriea/overlay_14104/overlay_14104_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 776765937,
  "Size": 18491,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_playerstyles/futtutorial_playerstyles_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 585349709,
  "Size": 122220,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/play/futlgmeventopponentdetails/difficultyidedisplay_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 605912329,
  "Size": 793,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/crowdloops/beds_large_female.sbr",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 770768871,
  "Size": 260,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_playerstyles/pages/steps/tutorial_stepcontent_playerstyles_3_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 584804738,
  "Size": 5300,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/founders/loyaltybadge/fc_loyaltybadge_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 533151116,
  "Size": 1200,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/screens/worldmap/twmcontainer_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 511481434,
  "Size": 25325,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/debug/debugmenu/prefab/telstardebugmenuscrim_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 521378297,
  "Size": 614,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/careermode/careerrimedebughub_screen_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 544083792,
  "Size": 19696,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_onlinechampions/pages/sellscreen_pagespawner_onlinechampions_1_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 603929329,
  "Size": 9460,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/matchanalysis/summarytab_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 536720819,
  "Size": 24399,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tournamenttree/assets/connector/tournamenttree_connector_bracket_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 600486399,
  "Size": 4773,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/common/underhudinfooverlay_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 776254035,
  "Size": 4152,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/galleryenv/shelfgrids/assets/gallery_hub_shelfitemspawner_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 615143945,
  "Size": 86492,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/testdatabindings/ecscommandbindingstestprefab_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 536094871,
  "Size": 848,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/ssf/pa/wavecollections/bra_all_ssfpa_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 433663871,
  "Size": 22457,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/worldui/telstarworlduiconversationprompt_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 502396900,
  "Size": 12353,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tournamenttree/assets/match/tournamenttree_match_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 600370257,
  "Size": 15315,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/generic/overlay_9015/assets/9015_playerheadtile_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 779639273,
  "Size": 7859,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/overlaywidgets/14_seriea/seriea_lowerthird_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 777929721,
  "Size": 10321,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/ssf/pa/wavecollections/eng3_street_ssfpa_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 433077136,
  "Size": 32759,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/kickoff/teamselect/prefabs/teamselect_countrycycler_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 539656872,
  "Size": 21198,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_squadstraits/pages/steps/assets/tutorial_triangle_icon_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 579087157,
  "Size": 995,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/debug/collectionsdebug/futcollectionsdebugadmin_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 625633203,
  "Size": 35302,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/activityprompt/prefabs/telstaractivitypromptpanel_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 521058612,
  "Size": 3014,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/audioframework/dnpassetcollection1_audiodata_demo_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 480991317,
  "Size": 291,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/cranium/widgets/fccranium_atgselectiontoggletoolbar_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 552807532,
  "Size": 27817,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/collections/components/gradingrewardinfo_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 630578194,
  "Size": 108821,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/debug/futrimeecsplayground3_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 624335130,
  "Size": 113982,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_template/assets/page/assets/sellscreen_page_2steps_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 602498478,
  "Size": 8194,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_academy/pages/sellscreen_pagespawner_academy_1_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 604601294,
  "Size": 9380,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/fusion/formationselection/fusionformationselection_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 617932873,
  "Size": 42209,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/ecsstadiumcreatorloadprefab_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 543801484,
  "Size": 1563,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/2dnegotiation/elementprefabs/element_clauses_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 573776615,
  "Size": 19036,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/screens/worldmap/markerlist/twm_playermarker_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 511624570,
  "Size": 22118,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/collections/tid/commonwidget/collectionstroke/collection_stroke_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 625996082,
  "Size": 3067,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/widgets/telstarnameplate_listitem_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 502761968,
  "Size": 6139,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/screens/interactivekiosk/telstarinteractivekioskscreen_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 514759632,
  "Size": 16916,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_chemistryoverview/pages/steps/tutorial_stepcontent_chemistryoverview_5_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 597380187,
  "Size": 85253,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/matchanalysis/possessiontab_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 537104040,
  "Size": 33585,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/screens/mypro/myproscreen_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 513500318,
  "Size": 49145,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/inworldfootball/inworldfootball_reticle_ecsviewprefab_telstarhudviewbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 518798047,
  "Size": 3431,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/globalprefabs/overlayprefabs_ea/fctile_assets/fctile_variants/fctile_teamname_home_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 778906221,
  "Size": 8844,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_rivalsweekly/pages/steps/sellscreen_stepcontent_rivalsweekly_2_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 602837543,
  "Size": 2670,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/avatarcustomizationhub/avatarlineupselect_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 546157226,
  "Size": 9780,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/oneclicksbc/1csbc_warningpopup_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 611105798,
  "Size": 33904,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/cranium/widgets/fccranium_craniumeyebrowimagecycler_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 551327273,
  "Size": 87968,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/cranium/widgets/fccranium_atgbutton_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 553175547,
  "Size": 19841,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sfx/playerwalla_male.sbr",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 489658374,
  "Size": 252,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/conversation_selector/prefabs/telstarconversationroot_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 519965699,
  "Size": 29626,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_draft/pages/sellscreen_pagespawner_draft_1_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 604478679,
  "Size": 9360,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/fusion/playercursors/fusionplayercursor_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 617886918,
  "Size": 1603,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/hud/base/2teamscore_3v3player_clocktimer_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 775260773,
  "Size": 12861,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/debug/debugmenu/prefab/telstardebugmaplocationlistitem_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 521466749,
  "Size": 3303,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/2dnegotiation/elementprefabs/tab_exchangeplayerselector_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 572727031,
  "Size": 35834,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/collections/components/taginfopanel_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 629622621,
  "Size": 2007,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/ssf/pa/wavecollections/eng1_all_ssfpa_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 433432287,
  "Size": 446,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/debug/telstardebugbutton_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 521105664,
  "Size": 2833,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_rivalsltdcheckpoint/pages/sellscreen_pagespawner_rivalsltdcheckpoint_1_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 603467970,
  "Size": 11620,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/telstarmapstoreoverlayprefab_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 503199834,
  "Size": 32142,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/kickoff/prematch/prefabs/prematch_teambranding_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 540723713,
  "Size": 633,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/kickoff/prematch/prefabs/kickoffprematch_detailedstats_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 541587725,
  "Size": 29447,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/speech/loccommentary/ara_sa/ara_sa_loccom_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 471740007,
  "Size": 990402,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/playeractions/carousel/playeractions_carouselitem_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 564815267,
  "Size": 11156,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/collections/components/collectionsstatsentry_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 631695137,
  "Size": 3456,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_lgm/futsellscreen_lgm_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 604138331,
  "Size": 11347,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/components/telstaruserscoredisplaywidget_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 775975006,
  "Size": 4693,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/crowdloops/ambience_neth.sbr",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 774456183,
  "Size": 256,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/avatarcustomizationhub/athletics/athletics_statitem_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 546473504,
  "Size": 658,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/informedoverlay/telstarinformedoverlayview_ecsviewprefab_telstarhudviewbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 518882965,
  "Size": 2718,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/speech/locannouncer/announcer_ger/announcer_ger_announcer_launch_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 475340237,
  "Size": 7908,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/streetfootball_matchresult/overlay_streetfootball_matchresult_content_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 774786606,
  "Size": 8788,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/kickoff/prematch/prefabs/kickoffprematch_template_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 541131194,
  "Size": 1964,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/cranium/widgets/fccranium_craniumgridfilter_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 550345375,
  "Size": 109028,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/avatarcustomizationhub/avatarselecthotspot_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 546117957,
  "Size": 6839,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/telstarhud_clientrealm_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 504297419,
  "Size": 2379,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/collections/components/bulletpointindicator_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 632259191,
  "Size": 611,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_template/assets/page/assets/sellscreen_headeranddescription_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 602560969,
  "Size": 2047,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_template/assets/sellscreen_base_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 602324615,
  "Size": 10332,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tournamenttree/assets/trophy/tournamenttree_trophy_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 599177433,
  "Size": 3843,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_sbcgroup/futtutorial_sbcgroup_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 583633049,
  "Size": 120799,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tournamenttree/assets/round/assets/tournamenttree_round_base_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 600249430,
  "Size": 4370,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tournamenttree/assets/screen/tournamenttree_screen_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 599450424,
  "Size": 41134,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/25telstarrush/overlay_25136/overlay_25136_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 779885932,
  "Size": 12437,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/2dnegotiation/waveformwidget/waveformaudio_widget_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 568598898,
  "Size": 772,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/misc/telstarholdbutton_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 517406928,
  "Size": 14892,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/dialogs/telstarserveralertprefab_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 521072542,
  "Size": 2473,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_chemistryoverview/pages/steps/assets/tutorial_chemistryoverview_icon_divider_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 598341980,
  "Size": 1079,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/kickoff/prematch/prefabs/kickoffprematchconfig_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 540771950,
  "Size": 56068,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/favouriteteam/widgets/pagination/fc_favoriteteam_paginationdot_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 533210774,
  "Size": 12335,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/matchanalysis/shootingtab_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 536888421,
  "Size": 36273,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/avatarcustomizationhub/athletics/fc_graphslider_athletics_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 546221302,
  "Size": 22908,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/2dnegotiation/elementprefabs/element_startdate_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 573146853,
  "Size": 27213,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/screens/template/telstarscreentemplate_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 512276223,
  "Size": 1955,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_squadcontinuousswap/futtutorial_squadcontinuousswap_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 582964371,
  "Size": 120931,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/speech/loccommentary/tur_tr/tur_tr_loccom_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 433906837,
  "Size": 928634,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/2dnegotiation/elementprefabs/element_achivementslot_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 573937201,
  "Size": 16926,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/kickoff/prematch/prefabs/prematch_conversionrate_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 540762443,
  "Size": 756,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/penta/commentary/database/eng_us_penta_commentary_loccom_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 480788470,
  "Size": 63051,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/collections/components/collectionstag_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 631654635,
  "Size": 8555,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_squadsplayerswap/pages/steps/assets/tutorial_squadsplayerswap_itemimage_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 582281020,
  "Size": 1207,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/crowdreactions/reactions_all_sizes_common_male.sbr",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 754493052,
  "Size": 278,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/notifications/telstarnotificationview_ecsviewprefab_telstarhudviewbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 518413957,
  "Size": 19860,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/crowdreactions/reactions_all_sizes_common.sbr",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 754497743,
  "Size": 273,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/galleryenv/itemgridbuilder/gallery_hub_itemspawner_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 616105560,
  "Size": 84864,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/oneclicksbc/futoneclicksbc/1csbc_requirementitem_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 610709607,
  "Size": 858,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/clubsdynamiceventbracket/clubsdynamiceventbracket_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 560390592,
  "Size": 42669,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/settingsoverlay/ecs_settingsoverlayscreen_subtitles_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 522861254,
  "Size": 92059,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/speech/loccommentary/kor_kr/kor_kr_loccom_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 450409004,
  "Size": 931932,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_squadsplayerswap/pages/steps/tutorial_stepcontent_squadsplayerswap_4_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 580953137,
  "Size": 21614,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/speech/announcer/announcer_sb",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 478916537,
  "Size": 366,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_template/stepcontent/tutorial_stepcontent_2step_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 577797763,
  "Size": 991,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_rivalsstageevent/futsellscreen_rivalsstageevent_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 603342878,
  "Size": 12935,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/screens/mypro/rewarditem_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 513489841,
  "Size": 1494,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/crowdreactions/reactions_all_sizes_latin_and_spain.sbr",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 717693650,
  "Size": 282,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/accessibility/accessibility_item/fc_accessibility_prefab_item_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 574838588,
  "Size": 32395,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/penta/loccommentary/ita_it/ita_it_penta_commentary_loccom_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 479986149,
  "Size": 72224,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tournamenttree/assets/tile/tournamenttree_tile_elongated_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 599195344,
  "Size": 14342,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/settingsoverlay/pagination_item_overlayvariant_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 522591893,
  "Size": 7012,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_expandeditemviews/pages/steps/tutorial_stepcontent_expandeditemviews_3_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 592967475,
  "Size": 85390,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/collections/components/subsetsummary_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 629662492,
  "Size": 1399,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/penta/loccommentary/ger_de/ger_de_penta_commentary_loccom_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 480188789,
  "Size": 72224,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/partyjoinalert/telstaralertpartyoverlayview_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 518318413,
  "Size": 22000,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/debug/dynamicimagetest/dynamicimage_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 625500760,
  "Size": 854,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/conversation_selector/prefabs/telstarconversationroot_ecsviewprefab_telstarhudviewbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 519493147,
  "Size": 29620,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tournamenttree/assets/connector/assets/tournamenttree_connector_base_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 600529106,
  "Size": 3957,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/common/generictextoverlay_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 776622511,
  "Size": 865,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/telstarmapclubhouseoverlayprefab_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 503804734,
  "Size": 32459,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/fluxconverted/converter_missinglistcomponentprefab_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 542833075,
  "Size": 926,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/cranium/widgets/fccranium_photofitbutton_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 547506811,
  "Size": 102594,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/audioframework/audiodata_demo_sba",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 480992276,
  "Size": 200,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/screens/settings/settingsscreen_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 512697101,
  "Size": 40173,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_template/tutorial_itemholder/tutorial_playeritemholder_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 577277014,
  "Size": 84355,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/activityprompt/prefabs/telstaractivitypromptpanelqueued_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 521022443,
  "Size": 3148,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/ligaf/overlay_23097/overlay_23097_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 778410397,
  "Size": 16350,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_playtime/pages/sellscreen_pagespawner_playtime_1_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 603680940,
  "Size": 10720,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/screens/objectivetutorial/telstarobjectivetutorialstartedscreen_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 513262417,
  "Size": 3245,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/crowdreactions/reactions_large_latin_and_spain.sbr",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 640029325,
  "Size": 278,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/testecsinput/testecsinput1screen_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 535931274,
  "Size": 29331,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/cranium/widgets/fccranium_atgpanel_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 553032547,
  "Size": 4973,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/dynamicoverall/prefabs/dynamicovr_attributes_widget_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 566153857,
  "Size": 5048,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/components/telstarteamprogress_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 776161397,
  "Size": 2034,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_moments/futsellscreen_moments_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 604052533,
  "Size": 11395,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_template/stepcontent/tutorial_stepcontent_1stepenlarged_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 577801277,
  "Size": 1031,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_template/stepcontent/tutorial_stepcontent_3step_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 577794262,
  "Size": 991,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_chemistryoverview/pages/steps/assets/tutorial_chemistryoverview_annotation_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 598345929,
  "Size": 1269,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/screens/objectives/telstarobjectivesscreen_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 513289683,
  "Size": 37053,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/screens/appearance/telstarappearancescreen_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 516627268,
  "Size": 36199,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/telstarfrontend_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 504316446,
  "Size": 19908,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/kickoff/sideselect/prefabs/kickoffsideselect_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 540206241,
  "Size": 60260,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_galleryentry/pages/sellscreen_pagespawner_galleryentry_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 604274551,
  "Size": 9420,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/commonwidgets/spreadsheet/fc_spreadsheetwidget_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 566303612,
  "Size": 28294,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/crowdloops/beds_common_male.sbr",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 772025732,
  "Size": 259,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/ssf/ssf_crowdbank_penta.sbr",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 432223621,
  "Size": 255,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/matchanalysis/passingtab_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 537338146,
  "Size": 36268,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/collections/components/settile_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 629978380,
  "Size": 3982,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/shouts/ucc_nonlocalized.sbr",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 480993180,
  "Size": 255,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_chemistryoverview/pages/tutorial_pagespawner_chemistryoverview_2_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 596343095,
  "Size": 95932,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/collections/tid/gradingsequence/grade_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 625967706,
  "Size": 1700,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/screens/mypro/archetypespanel_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 513829163,
  "Size": 16083,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/main/gameoptions/prefabs/gameoptionsscreen/preferences_option_age_verification_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 533097786,
  "Size": 11384,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/kickoff/prematch/prefabs/prematch_h2hrecord_panel_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 540754414,
  "Size": 871,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/oneclicksbc/1csbc_compensationchallengerewardnode_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 613441374,
  "Size": 111079,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/ssf/pa/wavecollections/eng1_street_ssfpa_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 433256910,
  "Size": 32985,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_template/tutorial_template_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 577112531,
  "Size": 35397,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/telstartutorialmenuview_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 517581926,
  "Size": 1115,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/optin/widgets/orgitem/fc_optin_orgitem_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 531216690,
  "Size": 11282,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/crowdreactions/reactions_large_common_male.sbr",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 714029445,
  "Size": 274,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_1csbc/pages/sellscreen_pagespawner_1csbc_1_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 604725514,
  "Size": 9360,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/cranium/widgets/fccranium_buttonbackground_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 552644881,
  "Size": 5275,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_rivalsweekly/pages/sellscreen_pagespawner_rivalsweekly_1_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 603186101,
  "Size": 11407,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/components/telstaruserscoredisplay_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 776027920,
  "Size": 3961,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/playeractions/prefabs/actionsdetailitem_text_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 563407383,
  "Size": 3084,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/components/telstaruserdisplay/telstaruserdisplayname_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 776123174,
  "Size": 3267,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/crowdreactions/reactions_large_germany.sbr",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 672852757,
  "Size": 270,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_chemistryoverview/pages/steps/tutorial_stepcontent_chemistryoverview_4_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 597848144,
  "Size": 5667,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/debug/item2d/assets/itemdebug_backgrounds/itemdebug_backgrounds_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 620733779,
  "Size": 2637,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/crowdloops/ambience_gen.sbr",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 774465036,
  "Size": 255,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/legendselection/prefabs/playerattributestats_item_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 565670799,
  "Size": 875,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/collections/components/subsetnestedtile_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 629678896,
  "Size": 15096,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/debug/item2d/assets/itemdebug_annotations/itemdebug_annotations_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 620747356,
  "Size": 2674,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/fusion/squad/fusionsquad_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 617637413,
  "Size": 11094,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/debug/futrimeecsplayground4_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 623833043,
  "Size": 90171,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/music/goalanthem/goalanthemwave_demo_audiodata_demo_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 480979371,
  "Size": 396,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_expandeditemviews/pages/steps/tutorial_stepcontent_expandeditemviews_5_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 592031206,
  "Size": 85390,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/oneclicksbc/futoneclicksbc/1csbc_rewardpreview_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 610110512,
  "Size": 109562,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/pressstart/pressstart_assets/pillbutton/pillbutton_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 536353880,
  "Size": 8353,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/2dnegotiation/elementprefabs/element_achivements_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 574018070,
  "Size": 19056,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/cranium/widgets/fccranium_clickablebuttonprompt_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 552576566,
  "Size": 15773,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/oneclicksbc/1csbc_expiredcompensationpopup_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 612624823,
  "Size": 145093,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/fctelemetryecs/prefabs/tilegrid_exampleitem_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 542872366,
  "Size": 2525,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/conversation_selector/prefabs/prefab_conversation_ecsviewprefab_telstarhudviewbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 520099829,
  "Size": 29405,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tournamenttree/assets/tile/assets/tournamenttree_tile_state_default_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 599418064,
  "Size": 1972,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fifa/movies/moviesinstall_sba",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 502049255,
  "Size": 2344,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sfx/playerwalla_female.sbr",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 489661027,
  "Size": 254,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_onlinerivals/pages/steps/assets/sellscreen_onlinerivals_winstatus_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 603828512,
  "Size": 1363,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/worldui/telstarworlduimanager_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 502217389,
  "Size": 14157,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/overlaywidgets/23_ligaf/_lowerthird/ligaf_lowerthird_contentprefab_multisub_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 777870457,
  "Size": 3930,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/components/telstaruserdisplaymirrored_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 776079487,
  "Size": 3866,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/notifications/telstarnotificationview_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 518511960,
  "Size": 19866,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/debug/videotestground/utvideotestground_localmovieplayerwidget_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 619055655,
  "Size": 706,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/overlaywidgets/25_telstarrush/_fullpanel/telstarrush_fullpanel_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 777724629,
  "Size": 9360,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/playeractions/prefabs/actionsdetails_plusframe_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 563377565,
  "Size": 658,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/2dnegotiation/elementprefabs/element_stringcycler_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 573017116,
  "Size": 27228,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/matchanalysis/matchfactsproxy_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 537544595,
  "Size": 649,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_chemistryoverview/futtutorial_chemistryoverview_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 598354295,
  "Size": 122796,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/screens/worldmap/twmscreen/twmlegendtab_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 511301001,
  "Size": 16206,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/telstarscreenshelper_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 502823629,
  "Size": 1329,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/overlaywidgets/23_ligaf/ligaf_lowerthird_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 777771742,
  "Size": 12351,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/commonwidgets/signature/signature_widget_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 566525011,
  "Size": 1275,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/crowdreactions/goals_large.sbr",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 757778852,
  "Size": 258,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tournamenttree/assets/tile/assets/tournamenttree_outline_glow_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 599445601,
  "Size": 1143,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/matchanalysis/matchanalysis_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 537678670,
  "Size": 73482,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/careerrealavatarselection/prefabs/realplayerovrposition_item_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 567905576,
  "Size": 2432,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_template/assets/page/assets/sellscreen_page_1step_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 602529731,
  "Size": 8189,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tournamenttree/assets/tile/tournamenttree_tile_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 599275652,
  "Size": 13869,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/telstardebughud_ecsviewprefab_telstarhudviewbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 517585067,
  "Size": 975,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/speech/locannouncer/announcer_fre/announcer_fre_announcer_launch_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 475622187,
  "Size": 7908,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/25telstarrush/overlay_25003/overlay_25003_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 780417140,
  "Size": 9772,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_squadsplayerswap/futtutorial_squadsplayerswap_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 582284800,
  "Size": 126000,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/kickoff/teamselect/prefabs/teamselect_teamsetupcontrol_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 539176766,
  "Size": 46053,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/2dnegotiation/elementprefabs/element_wagesplit_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 572886185,
  "Size": 27124,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/hud/base/4v1playerscore_clockrounds_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 775004835,
  "Size": 9197,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/pappersonality/pappersonality_assets/personalityslot_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 536647941,
  "Size": 11074,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/components/textoverlaybaseview_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 775969621,
  "Size": 779,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/settingsoverlay/settingoverlaybutton_slider_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 522391619,
  "Size": 24919,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/simulationdepth/prefabs/simulationdepth_selectedleagueitem_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 562431176,
  "Size": 1915,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_academy/futsellscreen_academy_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 604637603,
  "Size": 11518,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/fctelemetryecs/prefabs/tilelist_exampleitem_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 542842594,
  "Size": 5165,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/careerteamselect/prefabs/careerteamselect_previewclub_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 567297290,
  "Size": 37562,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/careerteamselect/prefabs/trophytitleholder_item_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 567057187,
  "Size": 1003,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/generic/overlay_9132_assets/objectiverow_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 779389549,
  "Size": 6631,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/components/telstaruserdisplay/telstaruserdisplayavatar_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 776144104,
  "Size": 1487,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/ligaf/overlay_23013/overlay_23013_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 778769218,
  "Size": 16350,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/telstaranchordisplayhud_ecsviewprefab_telstarhudviewbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 517595974,
  "Size": 16974,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_playeroverview/futtutorial_playeroverview_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 587130749,
  "Size": 121812,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/conversation_selector/prefabs/prefab_conversation_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 520260300,
  "Size": 29411,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/generic/overlay_9132_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 779304936,
  "Size": 12288,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/rivalry/prefabs/rivalry_objectiveitem_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 563273171,
  "Size": 1938,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/playeractions/carousel/actions_carouselwidget_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 564852298,
  "Size": 19453,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/matchanalysis/eventstab_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 538205570,
  "Size": 19796,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/screens/queue/telstarqueuealert_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 512926139,
  "Size": 37111,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/avatarcustomizationhub/careertype/prefabs/careertype_buttonitem_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 546054465,
  "Size": 11912,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/debug/futrimeecsplayground5_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 623220851,
  "Size": 113614,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/telstartutorialtooltip_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 502817955,
  "Size": 641,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/misc/telstartabbartab_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 517281489,
  "Size": 2181,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/debug/videotestground/utvideotestground_movieplayerwidget_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 619049606,
  "Size": 847,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/profile/fcprofilescreen/clubsummary_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 531098247,
  "Size": 548,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/avatarcustomizationhub/avatarselectpointer_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 546112321,
  "Size": 1015,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/debug/singlecardview_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 619588633,
  "Size": 84449,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/inworldfootball/inworldfootball_shotdistancehud_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 518788437,
  "Size": 2223,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/dynamicoverall/prefabs/dovr_attribute_item_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 566183736,
  "Size": 4754,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/fluxconverted/converter_missingcomponentprefab_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 542837296,
  "Size": 906,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_draft/futsellscreen_draft_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 604515029,
  "Size": 11371,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/oneclicksbc/1csbc_gridsection_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 611412912,
  "Size": 124774,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_squadsplayerswap/pages/tutorial_pagespawner_squadsplayerswap_2_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 579738730,
  "Size": 29687,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/2dnegotiation/negotiation_phone_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 572517127,
  "Size": 39597,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/components/telstarplayerinformationuserdisplay_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 776183309,
  "Size": 4390,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/profile/fcprofilescreen/privacysettingbutton_toggle_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 530941048,
  "Size": 23644,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_rivalsweekly/futsellscreen_rivalsweekly_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 603227898,
  "Size": 13432,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/worldui/telstarworlduibasicinteract_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 502551823,
  "Size": 11784,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/telstaractivityqueuehud_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 517935978,
  "Size": 18290,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/fctelemetryecs/prefabs/fc_ecstelemetry_screen1_root_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 543393128,
  "Size": 61286,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/debug/debugmenu/prefab/telstardebugsettingsmenu_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 521346626,
  "Size": 4723,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/play/futlgmeventopponentdetails/futlgmeventopponentdetails_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 604930589,
  "Size": 139121,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/telstaractivityqueuehud_ecsviewprefab_telstarhudviewbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 517812287,
  "Size": 18284,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sfx/be_sfx.sbr",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 490678019,
  "Size": 242,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_template/assets/page/assets/sellscreen_page_3steps_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 602467226,
  "Size": 8194,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/2dnegotiation/prefabs/tensionwidget_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 568883635,
  "Size": 2202,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_rivalsweekly/pages/steps/sellscreen_stepcontent_rivalsweekly_1_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 603172890,
  "Size": 2202,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/common/scoreupdateoverlay_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 776459513,
  "Size": 2865,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/commonwidgets/spreadsheet/prefabs/fc_spreadsheet_header_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 566241896,
  "Size": 1562,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_expandeditemviews/pages/steps/tutorial_stepcontent_expandeditemviews_1_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 593903745,
  "Size": 85390,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/optin/fc_optinscreen_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 531299222,
  "Size": 73685,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_expandeditemviews/pages/steps/tutorial_stepcontent_expandeditemviews_2_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 593435610,
  "Size": 85390,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/collections/subscreens/rewardspopup_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 628094352,
  "Size": 113125,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/activityprompt/queuescreen/ui_c_activity_queue_slot_ecsviewprefab_telstarhudviewbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 520920286,
  "Size": 1473,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/main/gameoptions/prefabs/preferencesscreen_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 532385125,
  "Size": 75899,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/crowdreactions/reactions_all_sizes_efig.sbr",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 727192442,
  "Size": 271,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/templates/fctemplatescreen_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 521928093,
  "Size": 1665,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/screens/ftue/telstarftuebranchingendview_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 514851138,
  "Size": 41840,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/oneclicksbc/1csbc_tab_button_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 611327269,
  "Size": 16344,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/crowdreactions/reactions_large_uk.sbr",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 640027095,
  "Size": 265,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/ssf/pa/wavecollections/eng3_pro_ssfpa_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 433253118,
  "Size": 446,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/speech/loccommentary/chs_cn/chs_cn_loccom_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 468655757,
  "Size": 982482,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_rivalsltdcheckpoint/pages/steps/assets/sellscreen_rivalsltdcheckpoint_labelicon_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 603460325,
  "Size": 1381,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/2dnegotiation/sumeditor/fc_sumeditor_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 568691915,
  "Size": 22760,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_squadsplayerswap/pages/steps/tutorial_stepcontent_squadsplayerswap_2_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 581049284,
  "Size": 105528,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/fusion/formationselection/fusiontestoption_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 617896837,
  "Size": 743,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/overlaywidgets/23_ligaf/_lowerthird/subpair_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 777837531,
  "Size": 818,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_template/assets/page/assets/sellscreen_page_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 602444678,
  "Size": 3996,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sandbox/craniumui/brt/craniumviewfallbackconfig",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 501221460,
  "Size": 126667,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/profile/fcprofilescreen/styledtile_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 530912315,
  "Size": 5497,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/ssf/pa/wavecollections/bra_street_ssfpa_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 433590593,
  "Size": 6778,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_lgm/pages/sellscreen_pagespawner_lgm_1_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 604101947,
  "Size": 9340,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/screens/postmatch/telstarpostmatchrushscreen_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 513130590,
  "Size": 7827,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/debug/debugmenu/prefab/telstaronlinedebugactivityteamlistitem_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 521230447,
  "Size": 3288,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/fusion/popupoverlay/fusionpopupoverlay_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 617699016,
  "Size": 35036,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/inworldfootball/inworldfootball_shotdistancehud_ecsviewprefab_telstarhudviewbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 518775360,
  "Size": 2217,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/telstardebughud_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 517591937,
  "Size": 981,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/overlaywidgets/14_seriea/_lowerthird/seriea_lowerthird_contentprefab_multisub_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 778043791,
  "Size": 6192,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_playeroverview/pages/steps/tutorial_stepcontent_playeroverview_1_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 586580997,
  "Size": 103692,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/debug/telstardebugactivearchetypeview_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 521126544,
  "Size": 11546,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/hud/base/3v1playerscore_clockroundstimer_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 775131552,
  "Size": 9454,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_rivalscheckpoint/futsellscreen_rivalscheckpoint_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 603601966,
  "Size": 11503,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/screens/tutorial/telstartutorialliveeventscreen_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 512254742,
  "Size": 3043,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/hud/base/3v1playerscore_clockrounds_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 775193812,
  "Size": 9313,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/ssf/playercalls/wavecollections/ssf_player_calls_demo_ssf_pc_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 432973578,
  "Size": 9570,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/collections/components/subsetinfopanel_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 629763880,
  "Size": 34506,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/screens/worldmap/markerlist/twm_marker_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 511901798,
  "Size": 22632,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/penta/loccommentary/spa_es/spa_es_penta_commentary_loccom_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 479395071,
  "Size": 72224,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/play/futlgmeventopponentdetails/assets/tournamentteamstats_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 605917144,
  "Size": 686,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_squadstraits/pages/steps/assets/tutorial_playstyle_icon_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 579092488,
  "Size": 1128,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_galleryentry/futsellscreen_galleryentry_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 604311327,
  "Size": 11453,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/25telstarrush/overlay_25002/overlay_25002_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 780491114,
  "Size": 9114,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/pappersonality/pappersonality_assets/personalitytype_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 536632874,
  "Size": 2768,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/telstarmapinfooverlayprefab/telstarmapinfooverlaylocationdetails_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 503740285,
  "Size": 13653,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_template/stepcontent/tutorial_stepcontent_contextline_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 577755156,
  "Size": 893,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/favouriteteam/widgets/carouselitem/fc_favouriteteam_carouselitem_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 533290382,
  "Size": 12056,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/kickoff/prematch/prefabs/kickoffprematch_controllersettings_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 541731745,
  "Size": 29649,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/profile/tab_button_fc_nonuppercase_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 530147895,
  "Size": 16047,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/speech/locannouncer/announcer_spa/announcer_spa_announcer_launch_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 474856648,
  "Size": 7908,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_chemistryoverview/pages/steps/assets/tutorial_chemistryoverview_icongroup_player_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 598337481,
  "Size": 1121,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/kickoff/prematch/prefabs/fc_teampitch_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 541919767,
  "Size": 5235,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/speech/locannouncer/announcer_ita/announcer_ita_announcer_launch_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 475099952,
  "Size": 7908,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/credits/credits_assets/creditscontrols/button_creditscontrol_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 543987593,
  "Size": 2728,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/debug/item2d/assets/itemdebug_colordebug_widget_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 620721691,
  "Size": 738,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/fusion/timer/fusiontimer_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 617570631,
  "Size": 2434,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/screens/worldmap/markerlist/twm_marker/twm_marker_gamestate_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 512029890,
  "Size": 785,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/hud/base/2teamscore_2v2player_clocktimer_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 775666225,
  "Size": 12861,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/screens/worldmap/markerlist/twm_markergridlist_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 511750945,
  "Size": 26039,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/crowdreactions/reactions_all_sizes_common_female.sbr",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 754494795,
  "Size": 280,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/kickoff/prematch/prefabs/prematch_h2hrecord_item_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 540758858,
  "Size": 643,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/seriea/overlay_14021/overlay_14021_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 777411991,
  "Size": 17123,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/screens/mypro/archetypealert_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 513937253,
  "Size": 1514,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/fluxconverted/converter_tilebackground_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 542826230,
  "Size": 1193,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/settingsoverlay/settingoverlaybutton_togglecolor_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 521937615,
  "Size": 35500,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_galleryfirstgrading/futsellscreen_galleryfirstgrading_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 604224701,
  "Size": 11537,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_social/pages/sellscreen_pagespawner_social_1_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 602664732,
  "Size": 9370,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/avatarcustomizationhub/careertype/prefabs/careertype_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 545921653,
  "Size": 20847,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/screens/worldmap/twmscreen_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 504605585,
  "Size": 70238,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/avatarcustomizationhub/archetype/prefabs/archetype_positionlistitem_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 546698325,
  "Size": 4341,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/debug/debugmenu/prefab/telstardebugmapmenu_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 521428885,
  "Size": 5485,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/generic/overlay_9002/overlay_9002_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 779675349,
  "Size": 13757,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/informedoverlay/telstarinformedoverlayview_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 518902587,
  "Size": 2724,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/founders/fc_founderclubmemberscreen_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 533160302,
  "Size": 3522,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/kickoff/teamselect/teamselect_teamscycler_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 539016959,
  "Size": 24718,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_rivalsltdcheckpoint/pages/steps/sellscreen_stepcontent_rivalsltdcheckpoint_2_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 603399179,
  "Size": 2855,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/overlaywidgets/25_telstarrush/_fullpanel/telstarrush_fullpanel_winner_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 777663298,
  "Size": 5079,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/settingsoverlay/fc_buttonprompt_touchenabled_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 522765096,
  "Size": 20279,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/debug/futrimeecsplayground8_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 621390190,
  "Size": 108601,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/simulationdepth/prefabs/simulationdepth_leagueitem_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 562436903,
  "Size": 15844,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_galleryfirstgrading/pages/sellscreen_pagespawner_galleryfirstgrading_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 604187797,
  "Size": 9490,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/careerrealavatarselection/prefabs/realmanagercellgrid_item_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 568003038,
  "Size": 11089,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/debug/debugmenu/prefab/telstardebugview_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 521275119,
  "Size": 10011,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sfx/propsfx.sbr",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 486703146,
  "Size": 243,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/misc/telstarmenubutton_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 517315780,
  "Size": 17557,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/systems/frostbitestartupdata",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 302843009,
  "Size": 1373567,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/simulationdepth/prefabs/simdepth_tabitem_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 562513987,
  "Size": 5063,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/2dnegotiation/sumeditor/prefabs/digitcycleritem_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 568605506,
  "Size": 15521,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/emotewheel/telstaremotewheelbase_ecsviewprefab_telstarhudviewbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 519297331,
  "Size": 16182,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/telstartutorialmenuview_ecsviewprefab_telstarhudviewbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 517555117,
  "Size": 1109,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/avatarcustomizationhub/personality/prefabs/avatar_personality_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 545290830,
  "Size": 24197,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/inworldfootball/inworldfootball_kickprogressbar_ecsviewprefab_telstarhudviewbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 518834833,
  "Size": 3158,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/ligaf/overlay_23096/overlay_23096_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 778498329,
  "Size": 16350,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_squadcontinuousswap/pages/tutorial_pagespawner_squadcontinuousswap_1_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 582927887,
  "Size": 9470,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_loans/pages/steps/tutorial_stepcontent_loans_1_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 589414105,
  "Size": 85327,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/debug/exampleplayerpositionhudview/exampleplayerpositionhudview_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 521183405,
  "Size": 1973,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tournamenttree/assets/round/tournamenttree_round_finals_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 600138034,
  "Size": 18816,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/avatarcustomizationhub/selectteam/avatar_selectteam_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 544194042,
  "Size": 51812,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/collections/tid/collector/collection_collectorlevelup_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 626021221,
  "Size": 7135,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/2dnegotiation/prefabs/negotiationphone_folder_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 568998716,
  "Size": 6889,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/kickoff/teamsidelabels/teamsidelabels_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 539008215,
  "Size": 1447,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/cranium/widgets/fccranium_craniumtabbutton_edithubtab_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 548939836,
  "Size": 97388,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/avatarcustomizationhub/realplayer/avatar_realplayergrid_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 545025619,
  "Size": 32263,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_transferlist/pages/tutorial_pagespawner_transferlist_1_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 576443846,
  "Size": 9400,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/collections/components/collectionstagemptysleeve_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 631646320,
  "Size": 1232,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_template/assets/page/sellscreen_pagespawner_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 602372154,
  "Size": 9236,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/matchanalysis/matchanalysispossessionstats_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 537556486,
  "Size": 18833,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/conversation_selector/prefabs/convmanagerroot_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 520535021,
  "Size": 30548,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/settingsoverlay/pagination_item_noinput_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 522630113,
  "Size": 9284,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_playtime/pages/steps/sellscreen_stepcontent_playtime_2_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 603660845,
  "Size": 1311,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/kickoff/prematch/prefabs/kickoffprematch_gamesettings_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 541449923,
  "Size": 29230,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/components/scoredisplay/telstarscoredisplaybase_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 776238622,
  "Size": 2871,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/telstarmapactivityoverlayprefab_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 503969982,
  "Size": 33063,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/penta/loccommentary/por_br/por_br_penta_commentary_loccom_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 479793307,
  "Size": 68670,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/overlaywidgets/14_seriea/_lowerthird/seriea_lowerthird_contentprefab_multiplayer_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 778069437,
  "Size": 6054,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/2dnegotiation/elementprefabs/element_achivements_bonusitem_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 574112449,
  "Size": 1924,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tournamenttree/assets/connector/assets/tournamenttree_connectorcorner_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 600521743,
  "Size": 1062,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/screens/worldmap/infooverlay/eventstatusdata_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 512237959,
  "Size": 838,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_template/stepcontent/tutorial_stepcontent_contextlabelwithline_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 577760505,
  "Size": 1209,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/emotewheel/telstaremotewheelhud_ecsviewprefab_telstarhudviewbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 519062032,
  "Size": 23795,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/avatarcustomizationhub/realplayer/avatar_realplayergrid/realplayergrid_cellitem_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 545255141,
  "Size": 2239,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/ssf/pa/wavecollections/bra_pro_ssfpa_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 433627365,
  "Size": 6577,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/avatarcustomizationhub/appearance/common/appearance_tabgroup_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 547000715,
  "Size": 25683,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/hud/base/3v1playerscore_clocktimer_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 775064819,
  "Size": 9424,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_squadstraits/pages/steps/tutorial_stepcontent_squadstraits_2_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 578528020,
  "Size": 103109,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/testecsinput/testecsinput2screen_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 535907608,
  "Size": 3442,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_squadsplayerswap/pages/steps/assets/tutorial_squadsplayerswap_promptheaderdescription_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 582170176,
  "Size": 20774,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/inworldfootball/inworldfootball_reticle_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 518819337,
  "Size": 3439,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/speech/commentary/eng_us/eng_us_loccom_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 475846588,
  "Size": 892529,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_squadbattle/pages/sellscreen_pagespawner_squadbattle_1_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 602575267,
  "Size": 9420,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/screens/store/storescreen_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 512287554,
  "Size": 40787,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/overlaywidgets/14_seriea/_lowerthird/seriea_lowerthird_contentprefab_infogeneral_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 778109564,
  "Size": 8813,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/2dnegotiation/prefabs/exchangeplayer_spreadsheet_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 569301758,
  "Size": 34595,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/worldui/telstarworlduiclubhouseinteract_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 502449331,
  "Size": 13770,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/generic/overlay_9002/assets/overlay_9002_ejected_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 779788183,
  "Size": 1231,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/speech/loccommentary/spa_es/spa_es_loccom_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 441422806,
  "Size": 932865,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/simulationdepth/simulationdepthmenu_screen_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 561928820,
  "Size": 79591,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/debug/debugkitswapmenu/prefab/debugkitswapmenu_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 521483877,
  "Size": 3114,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/legendselection/prefabs/legendsgrid_item_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 565677679,
  "Size": 14864,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/collections/subscreens/subsetscreen_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 626892570,
  "Size": 142951,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_rivalsltdcheckpoint/futsellscreen_rivalsltdcheckpoint_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 603510044,
  "Size": 13659,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/debug/videotestground/utvideotestground_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 619059090,
  "Size": 4951,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/avatarcustomizationhub/originstory/prefabs/fc_stringcycler_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 545550211,
  "Size": 17650,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_newitems/pages/tutorial_pagespawner_newitems_1_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 587763068,
  "Size": 9360,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/streetfootball_matchresult/overlay_streetfootball_matchresult_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 774499777,
  "Size": 18687,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_playtime/futsellscreen_playtime_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 603721639,
  "Size": 12737,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_squadsplayerswap/pages/tutorial_pagespawner_squadsplayerswap_1_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 580162991,
  "Size": 114972,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/collections/components/founditemsleeve_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 631174992,
  "Size": 85287,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sandbox/craniumui/uiroot/prefabs/craniumuiroot_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 500208979,
  "Size": 155198,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tournamenttree/assets/round/tournamenttree_round_finals_split_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 600010144,
  "Size": 21631,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/oneclicksbc/futoneclicksbc_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 605985202,
  "Size": 188420,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/avatarcustomizationhub/personality/prefabs/fc_menuheader_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 545279297,
  "Size": 683,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/matchanalysis/matchfactsentry_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 537548136,
  "Size": 1605,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tournamenttree/assets/confetti/assets/tournamenttree_particle_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 600588410,
  "Size": 7880,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/default_settings",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 638196553,
  "Size": 433703,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/overlaywidgets/14_seriea/_lowerthird/seriea_lowerthird_contentprefab_player_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 778011454,
  "Size": 8064,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/optin/widgets/textbox/fc_optin_textbox_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 531108515,
  "Size": 17101,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/hudbuttonprompt_tray_view_ecsviewprefab_telstarhudviewbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 518916868,
  "Size": 15388,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_dreamsquadintro/pages/tutorial_pagespawner_dreamsquadintro_1_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 595006327,
  "Size": 9430,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/avatarcustomizationhub/selectlegend/avatar_selectlegend_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 544655776,
  "Size": 70653,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/anchoreddisplay/anchordisplay_pipgridlist_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 521907936,
  "Size": 3427,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_loans/futtutorial_loans_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 589886879,
  "Size": 122171,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/managerjoboffer/prefabs/signatureprogress_variant_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 565328342,
  "Size": 1430,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_coinpurchase/pages/tutorial_pagespawner_coinpurchase_1_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 595675085,
  "Size": 9400,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/widgets/telstarnameplate_pve_listitem_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 502712915,
  "Size": 6159,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/speech/loccommentary/jpn_jp/jpn_jp_loccom_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 453396927,
  "Size": 1000722,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/oneclicksbc/assets/filter/assets/1csbc_filter_option_selector_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 610740952,
  "Size": 16125,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/overlaywidgets/14_seriea/_lowerthird/seriea_lowerthird_contentprefab_champions_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 778183482,
  "Size": 8185,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_transfertarget/futtutorial_transfertarget_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 575131377,
  "Size": 120871,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/commonwidgets/spreadsheet/prefabs/fc_spreadsheet_cell_text_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 566256483,
  "Size": 1835,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/screens/11v11dropin/telstar11v11dropinview_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 516825597,
  "Size": 42422,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_elgm/pages/sellscreen_pagespawner_elgm_1_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 604377083,
  "Size": 10451,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/onboarding/gameplayobjectives/onboardinggameplayobjectivesscreen_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 532094028,
  "Size": 5041,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_rivalsstageevent/pages/sellscreen_pagespawner_rivalsstageevent_1_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 603299358,
  "Size": 10902,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/playeractions/prefabs/actionsdetailitem_base_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 563425017,
  "Size": 2970,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/backgrounds/background_ecsviewprefab_backgroundsbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 633741920,
  "Size": 586,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/ui/fifaloadingscreen_sb",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 298766288,
  "Size": 5780,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/avatarcustomizationhub/originstory/prefabs/avatar_originstory_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 545646898,
  "Size": 37595,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/common/finishbanneroverlay_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 776629533,
  "Size": 13595,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/debug/debugkitswapmenu/prefab/debugkitselectorwidget_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 521505200,
  "Size": 1565,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tournamenttree/tournamenttree_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 598989593,
  "Size": 42500,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/pressstart/pressstart_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 536232791,
  "Size": 22509,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/onboarding/onboardingrewardsscreen/onboardingrewardsscreen_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 531769649,
  "Size": 57573,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/components/telstaruserdisplay_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 776101446,
  "Size": 3826,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/telstarmapactivityoverlayprefab/telstarmapoverlayrewarddetailsprefab_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 504136805,
  "Size": 734,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/common/timeisupoverlay_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 776279394,
  "Size": 1634,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/hud/base/4v1playerscore_clockroundstimer_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 774945414,
  "Size": 9222,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tournamenttree/assets/round/tournamenttree_round_semifinals_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 599624089,
  "Size": 21067,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/penta/loccommentary/spa_mx/spa_mx_penta_commentary_loccom_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 479165322,
  "Size": 68670,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_squadsplayerswap/pages/steps/tutorial_stepcontent_squadsplayerswap_1_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 581607652,
  "Size": 106845,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/emotewheel/telstaremotewheelhud_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 519190522,
  "Size": 23801,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/common/outofboundsoverlay_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 776615691,
  "Size": 1102,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_rivalsltdcheckpoint/pages/steps/sellscreen_stepcontent_rivalsltdcheckpoint_1_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 603448844,
  "Size": 2439,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_template/stepcontent/tutorial_stepcontent_contextbracket_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 577784834,
  "Size": 908,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/collections/subscreens/setlistscreen_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 627833568,
  "Size": 45122,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/25telstarrush/overlay_25120/overlay_25120_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 780059775,
  "Size": 9121,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/conversation_selector/prefabs/conversationoption_pill_ecsviewprefab_telstarhudviewbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 520674424,
  "Size": 25844,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/kickoff/prematch/prefabs/fc_teampitch_kit_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 541876227,
  "Size": 7809,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/play/futlgmeventopponentdetails/assets/futlgmevent_difficultyselectiontab_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 605918973,
  "Size": 13639,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/globalprefabs/overlayprefabs_ea/fctile_assets/fctile_variants/fctile_league_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 779143343,
  "Size": 8505,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_template/stepcontent/tutorial_stepcontent_contextline_lshape_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 577749838,
  "Size": 928,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/overlays/tutorials/prefabs/tutorialscrolllist_item_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 565270557,
  "Size": 12238,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/careerteamselect/prefabs/trophytitledomestic_item_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 567072132,
  "Size": 673,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/globalprefabs/overlayprefabs_ea/fctile_assets/fctile_spawner_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 779299002,
  "Size": 1454,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/collections/subscreens/gradingscreen_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 628724751,
  "Size": 153071,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/oneclicksbc/assets/1csbc_circleloading_animated_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 611075076,
  "Size": 1183,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/worldui/telstarclubhouseinteractpanel_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 502653084,
  "Size": 1038,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/anchoreddisplay/telstarworldindicator_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 521829207,
  "Size": 14274,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_expandeditemviews/pages/steps/tutorial_stepcontent_expandeditemviews_6_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 591563071,
  "Size": 85390,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/accessibility/accessibility_item/fc_accessibility_prefab_backgroundhighlighted_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 574995785,
  "Size": 763,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_squadstraits/pages/tutorial_pagespawner_squadstraits_1_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 577804858,
  "Size": 113427,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/ssf/pa/database/ssfpadatabasegroup_ssfpa_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 433792306,
  "Size": 30377,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_playtime/pages/steps/sellscreen_stepcontent_playtime_3_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 603651620,
  "Size": 1583,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/avatarcustomizationhub/athletics/avatar_athletics_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 546339210,
  "Size": 24252,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/ssf/pa/wavecollections/eng1_pro_ssfpa_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 433430390,
  "Size": 446,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_transferlist/futtutorial_transferlist_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 576480224,
  "Size": 120847,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/misc/telstartabbarwithcontent_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 517271739,
  "Size": 1281,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/rivalry/rivalry_menu_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 562657857,
  "Size": 66466,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/matchanalysis/eventrow_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 538321895,
  "Size": 1607,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/debug/item2d/fut_rimetest_view_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 620063312,
  "Size": 111441,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/collections/collectionshub_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 632260884,
  "Size": 210786,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/screens/loadingscreens/kickaboutsloadingscreen_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 514085210,
  "Size": 19157,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/demos/easelayoutsize/widgets/demo_easelayoutsize_example_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 543810037,
  "Size": 2724,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/playeractions/prefabs/actionslist_item_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 563281875,
  "Size": 16112,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/hud/base/1v1playerscore_clockroundstimer_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 775909317,
  "Size": 12976,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_playerstyles/pages/steps/tutorial_stepcontent_playerstyles_1_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 584847673,
  "Size": 84915,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tournamenttree/assets/tile/assets/tournamenttree_tile_state_teaminfo_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 599356093,
  "Size": 9996,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/collections/components/collectionsstats_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 631719799,
  "Size": 4381,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_squadbattle/futsellscreen_squadbattle_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 602611711,
  "Size": 11443,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/telstarmaprushportaloverlayview_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 503413348,
  "Size": 32284,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/avatarcustomizationhub/appearance/common/appearance_tabitem_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 546982036,
  "Size": 4273,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/26telstarstreet/overlay_26139/overlay_26139_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 779793356,
  "Size": 14032,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/kickoff/prematch/prefabs/fc_teampitch_player_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 541870761,
  "Size": 1443,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_playerstyles/pages/steps/assets/tutorial_playerstyles_styleitem_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 585315212,
  "Size": 4327,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/scheduling/schedulingloading_screen_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 562536699,
  "Size": 15762,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/collections/components/collectionsitemsleeve_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 631773074,
  "Size": 87990,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tournamenttree/assets/connector/assets/tournamenttree_connectorline_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 600515678,
  "Size": 731,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/oneclicksbc/assets/1csbc_popup_maxselectionreached_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 611055112,
  "Size": 3174,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/backgrounds/telstarmainmenubackground_ecsviewprefab_telstarbackgroundsbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 521814680,
  "Size": 3319,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/scheduling/prefabs/scheduling_resultitem_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 562654653,
  "Size": 1008,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/commonwidgets/spreadsheet/prefabs/fc_spreadsheet_cell_dynamicovrrating_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 566278517,
  "Size": 4727,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_expandeditemviews/pages/tutorial_pagespawner_expandeditemviews_2_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 590522651,
  "Size": 94278,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_elgm/futsellscreen_elgm_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 604421380,
  "Size": 12460,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_transfertarget/pages/tutorial_pagespawner_transfertarget_1_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 575003581,
  "Size": 9420,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/oneclicksbc/1csbc_griditemspawner_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 612086139,
  "Size": 101016,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/partyjoinalert/telstaralertpartyoverlayview_ecsviewprefab_telstarhudviewbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 518016566,
  "Size": 21994,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/avatarcustomizationhub/originstory/prefabs/fc_stringcyclertitle_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 545461931,
  "Size": 15570,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/common/animatedwarningtextoverlaybase_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 776684951,
  "Size": 1044,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/teamtype/prefabs/teamtypescreen_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 561697635,
  "Size": 45874,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/ssf/pa/wavecollections/all_all_ssfpa_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 433784214,
  "Size": 1165,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/animationrandomizer_prefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 779791289,
  "Size": 212,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/collections/components/gradeinfo_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 631161581,
  "Size": 2193,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/25telstarrush/overlay_25012/overlay_25012_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 780225916,
  "Size": 11141,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/crowdloops/beds_large_latin_and_spain.sbr",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 757794701,
  "Size": 269,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/telstarmenutile_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 502833292,
  "Size": 37846,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/avatarcustomizationhub/archetype/prefabs/avatar_archetypes_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 546478468,
  "Size": 36800,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/globalprefabs/overlayprefabs_ea/fctile_assets/fctile_variants/fctile_crest_away_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 779260623,
  "Size": 8525,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_playeroverview/pages/tutorial_pagespawner_playeroverview_1_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 585984706,
  "Size": 112289,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_playerstyles/pages/steps/assets/tutorial_playerstyles_styleattributelevel_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 585343844,
  "Size": 856,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_onlinerivals/futsellscreen_onlinerivals_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 603876430,
  "Size": 12748,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/notifications/telstarnotificationbase_ecsviewprefab_telstarhudviewbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 518597846,
  "Size": 19289,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/commonwidgets/spreadsheet/prefabs/fc_spreadsheet_rowbg_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 566235623,
  "Size": 1065,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/components/telstarteamprogress/telstarteamprogressicon_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 776172071,
  "Size": 1487,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/ssf/playercalls/ssfplayercall_sb",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 433043733,
  "Size": 200,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/localizationtestingecsprefabasset_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 778300463,
  "Size": 3621,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/ssf/pa/wavecollections/dut_all_ssfpa_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 433473879,
  "Size": 21805,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/hud/elements/clockroundstimer/clockroundstimernew_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 774826592,
  "Size": 3267,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/cranium/widgets/fccranium_craniumcolorcycler_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 552170530,
  "Size": 86455,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_loans/pages/steps/assets/tutorial_loans_statusicon_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 589882791,
  "Size": 1007,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/oneclicksbc/futoneclicksbc/1csbc_progressbar_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 610711875,
  "Size": 4434,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sfx/bootflow.sbr",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 489663684,
  "Size": 244,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/debug/item2d/assets/itemdebug_rimeflash_indicator_e_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 620709626,
  "Size": 651,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_dreamsquadintro/futtutorial_dreamsquadintro_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 595042750,
  "Size": 120883,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/kickoff/utils/fc_navbar_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 538535673,
  "Size": 35407,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/main/onboarding/beginnersjourney/beginnersjourneyscreen_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 532133977,
  "Size": 41894,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/activityprompt/prefabs/ui_c_gen_button_prompt_ecsviewprefab_telstarhudviewbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 520934991,
  "Size": 5887,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/music/cinematics/scenes/livinghubs/win/cm_livinghubs_win_demo_audiodata_demo_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 480989486,
  "Size": 496,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/overlaywidgets/23_ligaf/_lowerthird/ligaf_lowerthird_contentprefab_commentator_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 777903783,
  "Size": 4161,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/activityprompt/prefabs/ui_c_gen_button_prompt_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 520975233,
  "Size": 5893,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/careerteamselect/prefabs/careerteamselect_teaminfopanel_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 567091912,
  "Size": 37544,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/speech/loccommentary/pol_pl/pol_pl_loccom_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 447424873,
  "Size": 951086,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/globalprefabs/overlayprefabs_ea/fctile_assets/fctile_variants/fctile_scoreagg_away_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 779028830,
  "Size": 8540,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/common/playerinformationbanner_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 776475648,
  "Size": 17938,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/screens/loadingscreens/matchupdetails_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 514043611,
  "Size": 3534,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/debug/futrimeecsplayground6_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 622650138,
  "Size": 94978,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/ssf/pa/wavecollections/eng3_all_ssfpa_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 433255015,
  "Size": 446,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/widgets/telstarnameplateprefab_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 502669129,
  "Size": 4323,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/telstaranchordisplayhud_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 517717552,
  "Size": 16980,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_social/futsellscreen_social_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 602701098,
  "Size": 11383,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/penta/loccommentary/ara_sa/ara_sa_penta_commentary_loccom_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 480595725,
  "Size": 68670,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/screens/worldmap/infooverlay/twmoverlayobjectiveitem_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 512035343,
  "Size": 10618,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tournamenttree/assets/round/tournamenttree_round_quarterfinals_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 599882392,
  "Size": 21517,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/screens/postmatch/telstarpostmatchkickaboutsscreen_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 513193965,
  "Size": 10740,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/2dnegotiation/elementprefabs/element_base_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 573870958,
  "Size": 10449,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/fusion/formationselection/fusionformationtacticoption_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 617900538,
  "Size": 4663,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/emotewheel/telstaremotewheelbase_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 519376441,
  "Size": 16188,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/screens/exitoptions/telstarexitoptionsscreen_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 515406011,
  "Size": 40002,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/misc/telstarbutton_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 517536930,
  "Size": 1468,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/pappersonality/pappersonality_assets/trait_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 536587173,
  "Size": 9460,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/speech/loccommentary/ger_de/ger_de_loccom_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 459597929,
  "Size": 930680,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fc/fc_gameconfig",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 633750127,
  "Size": 568112,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/generic/overlay_9099_assets/goal_shot_texture_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 779416513,
  "Size": 1032,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/misc/telstarscrimpattern_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 517310876,
  "Size": 596,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/demos/easelayoutsize/demo_easelayoutsize_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 543829416,
  "Size": 4012,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/screens/worldmap/infooverlay/telstarmapinteractivecharacteroverlayprefab_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 512094971,
  "Size": 32362,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/seriea/overlay_14097/overlay_14097_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 777053920,
  "Size": 16369,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/speech/announcer/announcer_00_eng2/announcer_eng2_announcer_launch_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 478918125,
  "Size": 6616,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/settingsoverlay/settingoverlaybutton_toggle_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 522186247,
  "Size": 35115,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tournamenttree/assets/match/tournamenttree_match_elongated_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 600278457,
  "Size": 15909,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/ssf/playercalls/database/ssfplayercalldatabasegroup_ssf_pc_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 433045122,
  "Size": 8060,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/main/gameoptions/prefabs/gameoptionsscreen/preferences_option_language_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 532914905,
  "Size": 26866,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/oneclicksbc/assets/filter/1csbc_filters_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 610831975,
  "Size": 42249,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/debug/debugmenu/prefab/telstardebugmenu_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 521398910,
  "Size": 4683,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/cranium/widgets/fccranium_craniumtextcycler_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 548500561,
  "Size": 87406,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/matchanalysis/defendingtab_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 538329585,
  "Size": 36278,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/generic/overlay_9072/overlay_9072_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 779419960,
  "Size": 9124,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/ligaf/overlay_23104/overlay_23104_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 778324388,
  "Size": 16350,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/cranium/widgets/fccranium_atgiconbutton_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 553064086,
  "Size": 19087,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_rivalscheckpoint/pages/sellscreen_pagespawner_rivalscheckpoint_1_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 603565040,
  "Size": 9470,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/telstarmapinfooverlayprefab_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 503581167,
  "Size": 32051,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/fctelemetryecs/prefabs/fc_ecstelemetry_screen2_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 542977406,
  "Size": 22886,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_playtime/pages/steps/sellscreen_stepcontent_playtime_1_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 603670755,
  "Size": 1583,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/penta/loccommentary/fre_fr/fre_fr_penta_commentary_loccom_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 480392272,
  "Size": 72730,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/ssf/pa/wavecollections/dut_street_ssfpa_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 433434183,
  "Size": 7010,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/kickoff/teamselect/prefabs/teamselect_gendertype_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 539611138,
  "Size": 9104,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/seriea/overlay_14044/overlay_14044_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 777311325,
  "Size": 18512,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/components/telstaruserdisplaywidget_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 776052130,
  "Size": 4318,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/dialogs/telstarserveralertprefab_ecsviewprefab_telstardialogviewbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 521093078,
  "Size": 2476,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/ssf/environment_11v11arena.sbr",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 432225527,
  "Size": 258,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/speech/loccommentary/ita_it/ita_it_loccom_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 456545347,
  "Size": 971186,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_academy/pages/sellscreen_pagespawner_academy_2_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 604564515,
  "Size": 9380,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/kickoff/prematch/prefabs/prematch_matchresultpill_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 540746502,
  "Size": 1103,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/screens/lore/telstarlorepopup_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 513943593,
  "Size": 19134,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_rivalsstageevent/pages/steps/sellscreen_stepcontent_rivalsstageevent_2_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 603282340,
  "Size": 2283,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/kickoff/teamselect/prefabs/fc_ratingstar_item_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 540196837,
  "Size": 2285,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/avatarcustomizationhub/selectlegend/selectlegend_tileprefab_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 544485152,
  "Size": 30860,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/settingsoverlay/ecs_settingsoverlayscreen_overheadindicator_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 529014870,
  "Size": 75928,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/2dnegotiation/prefabs/scoutrecommendationpopup_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 568900702,
  "Size": 20082,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/2dnegotiation/prefabs/negotiationphone_caller_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 569103978,
  "Size": 6416,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/common/screenwipebanner_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 776395836,
  "Size": 13862,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/cranium/widgets/fccranium_atgtabbutton_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 552676101,
  "Size": 22364,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/common/tiebreakoverlay_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 776304106,
  "Size": 1917,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_squadstraits/futtutorial_squadstraits_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 579101780,
  "Size": 123083,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/worldui/telstarworldinteractbutton_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 502601507,
  "Size": 10832,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/globalprefabs/overlayprefabs_ea/fctile_assets/fctile_variants/fctile_score_home_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 779066933,
  "Size": 8525,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/debug/item2d/assets/itemdebug_rimeflash_indicator_s_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 620706298,
  "Size": 765,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/galleryenv/shelfgrids/gallery_hub_shelfgrids_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 614638861,
  "Size": 88308,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/settingsoverlay/ecs_settingsoverlayscreen_colorblind_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 529766971,
  "Size": 76555,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/fctelemetryecs/prefabs/fc_ecstelemetry_screen1_tab1_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 543284440,
  "Size": 17037,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/overlaywidgets/23_ligaf/_lowerthird/ligaf_lowerthird_contentprefab_player_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 777847426,
  "Size": 5512,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/overlaywidgets/14_seriea/_lowerthird/seriea_multisub_playerinfo_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 777975003,
  "Size": 767,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/ssf/overlay_15012_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 776705753,
  "Size": 7370,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/main/gameoptions/prefabs/gameoptionsscreen/preferences_option_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 533044774,
  "Size": 11179,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/globalprefabs/overlayprefabs_ea/fctile_assets/fctile_variants/fctile_teamname_away_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 778951159,
  "Size": 8844,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/overlaywidgets/9_generic/ecsfctile/ecsfctile_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 777628012,
  "Size": 5201,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/activityprompt/prefabs/telstaractivitypromptpanelqueued_ecsviewprefab_telstarhudviewbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 520997970,
  "Size": 3142,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/screens/editemotewheel/telstareditemotewheelscreen_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 515626306,
  "Size": 23120,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/commonwidgets/selectionglow/cmselectionglow_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 566543914,
  "Size": 2679,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/misc/telstarbuttonprompt_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 517500459,
  "Size": 9112,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/crowdreactions/reactions_all_sizes_efig_male.sbr",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 720217902,
  "Size": 276,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/debug/futdynamicassetstest_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 625447316,
  "Size": 5232,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/cranium/widgets/fccranium_craniumdynamicimagecycler_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 551767285,
  "Size": 85967,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/ssf/pa/wavecollections/dut_pro_ssfpa_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 433471979,
  "Size": 441,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_template/assets/page/assets/sellscreen_stepprefab_placeholder_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 602408693,
  "Size": 953,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/careertype/prefabs/careertypescreen_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 566808246,
  "Size": 46424,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/collections/components/gallerytitlewidget_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 631169399,
  "Size": 601,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/commonwidgets/careercycler/careerstringcycler_item_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 566569260,
  "Size": 25880,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/hud/base/2teamscore_2v2player_clockroundstimer_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 775725878,
  "Size": 13012,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/rivalry/prefabs/rivalry_playerinfo_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 563234639,
  "Size": 5606,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/overlaywidgets/25_telstarrush/_fullpanel/telstarrush_fullpanel_minitextdisplay_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 777712054,
  "Size": 3001,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/conversation_selector/prefabs/convmanagerroot_ecsviewprefab_telstarhudviewbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 520393539,
  "Size": 30542,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/debug/debugmenu/prefab/telstaronlinedebugview_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 521196820,
  "Size": 4496,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_chemistryoverview/pages/tutorial_pagespawner_chemistryoverview_1_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 596876775,
  "Size": 94573,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_onlinerivals/pages/steps/sellscreen_stepcontent_onlinerivals_1_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 603775034,
  "Size": 2125,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/kickoff/prematch/prefabs/prematch_matchsetting_panel_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 540733849,
  "Size": 1026,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/kickoff/kickoffkitselect_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 542553435,
  "Size": 46791,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/avatarcustomizationhub/appearance/common/appearance_stringcycler_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 547125733,
  "Size": 18895,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/debug/futrimeecsplayground2_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 624949440,
  "Size": 89178,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/2dnegotiation/prefabs/negotiation_budgetlistitem_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 569291365,
  "Size": 1542,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/rivalry/prefabs/rivalry_rewarditem_large_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 563200490,
  "Size": 2828,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/fusion/squad/fusionsquadoverview_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 617588532,
  "Size": 9848,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/debug/squaditems/squaditemholder_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 619585369,
  "Size": 693,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/components/telstarteamprogress/telstarteamprogressbar_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 776179680,
  "Size": 757,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/profile/fcprofilescreen_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 530249241,
  "Size": 79525,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/postmatchexittimer_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 517251297,
  "Size": 1952,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/telstarmap11v11dropinoverlayprefab_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 504142739,
  "Size": 32172,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/credits/credits_assets/creditscontrols_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 543965704,
  "Size": 3694,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/settingsoverlay/settingoverlaybutton_base_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 522541965,
  "Size": 7727,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/fctelemetryecs/prefabs/fc_ecstelemetry_screen1_tab2_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 543103781,
  "Size": 26548,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/careermode/debughubgrid_item_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 544000509,
  "Size": 13974,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/activityprompt/prefabs/telstaractivitypromptpanel_ecsviewprefab_telstarhudviewbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 521035345,
  "Size": 3008,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/favouriteteam/widgets/arrowbutton/fc_favouriteteam_arrowbutton_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 533416604,
  "Size": 2957,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/activityprompt/queuescreen/ui_c_activity_queue_slot_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 520929120,
  "Size": 1479,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/globalprefabs/overlayprefabs_ea/fctile_assets/fctile_variants/fctile_scoreagg_home_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 778990644,
  "Size": 8540,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/components/telstarteamprogressmirrored_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 776151622,
  "Size": 2185,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_coinpurchase/futtutorial_coinpurchase_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 595711857,
  "Size": 120847,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tournamenttree/assets/tile/assets/tournamenttree_tile_background_left_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 599441709,
  "Size": 859,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/music/stinger/stinger_generic_demo_audiodata_demo_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 480977566,
  "Size": 388,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/credits/credits_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 543860604,
  "Size": 9807,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/commonwidgets/separator/separator_widget_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 566532367,
  "Size": 2084,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_1csbc/pages/sellscreen_pagespawner_1csbc_2_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 604688780,
  "Size": 9360,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tournamenttree/assets/round/tournamenttree_round_roundof16_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 599746003,
  "Size": 21497,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/kickoff/teamselect/prefabs/kickoffteamselect_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 539775060,
  "Size": 68554,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/speech/commentary/commentary_sb",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 478912694,
  "Size": 528,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/crowdreactions/reactions_large_efig_male.sbr",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 672854966,
  "Size": 272,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/misc/telstartab_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 517299140,
  "Size": 1614,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/kickoff/utils/deprecated_fc_pillbutton_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 538875334,
  "Size": 27772,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/crowdreactions/reactions_all_sizes_uk.sbr",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 717691076,
  "Size": 269,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/common/simplebanneroverlay_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 776325221,
  "Size": 13595,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/overlaywidgets/ecsbaseoverlay_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 777615036,
  "Size": 2606,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/overlaywidgets/14_seriea/_lowerthird/seriea_lowerthird_contentprefab_commentator_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 778146942,
  "Size": 8000,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/onboarding/onboardingrewardsscreen/onboardingrewardsscreen_reward_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 531763378,
  "Size": 698,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/careerrealavatarselection/prefabs/realplayercellgrid_item_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 567924066,
  "Size": 11286,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/generic/overlay_9002/assets/overlay_9002_redcard_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 779786395,
  "Size": 692,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/avatarcustomizationhub/personality/prefabs/fc_playerinforating_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 545268124,
  "Size": 1697,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/2dnegotiation/elementprefabs/element_instalments_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 573460262,
  "Size": 16911,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/cranium/widgets/fccranium_atgradiobutton_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 552960010,
  "Size": 14759,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/hud/base/1v1playerscore_clocktimer_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 775850980,
  "Size": 12831,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_sbcgroup/pages/tutorial_pagespawner_sbcgroup_1_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 583596737,
  "Size": 9360,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/debug/futrimeecsplayground7_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 621981799,
  "Size": 121629,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/careerteamselect/prefabs/categoriespriority_item_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 567083182,
  "Size": 912,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_chemistryoverview/pages/steps/tutorial_stepcontent_chemistryoverview_1_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 597867028,
  "Size": 85971,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/collections/components/rewardinfo_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 629994872,
  "Size": 108786,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_playerstyles/pages/tutorial_pagespawner_playerstyles_1_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 584265230,
  "Size": 94845,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_template/stepcontent/tutorial_stepcontent_contextlabel_withgenderselection_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 577773360,
  "Size": 998,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/kickoff/prematch/prefabs/prematch_panelheader_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 540730124,
  "Size": 628,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/dynamicoverall/dynamicovr_widget_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 566210212,
  "Size": 4435,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_1csbc/futsellscreen_1csbc_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 604761798,
  "Size": 11490,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/kickoff/matchtype/prefabs/kickoffmatchtypeselect_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 542176096,
  "Size": 69249,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/avatarcustomizationhub/appearance/common/appearancegrid_item_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 546966985,
  "Size": 2610,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/crowdloops/ambience_drum.sbr",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 774490428,
  "Size": 256,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/debug/debughome/futrimeecsplaygroundtile_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 625508631,
  "Size": 8570,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/ligaf/overlay_23021/overlay_23021_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 778674984,
  "Size": 17026,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/backgrounds/telstarmainmenubackground_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 521515885,
  "Size": 3313,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/collections/tid/gradingsequence/gradeicon_animation_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 625832228,
  "Size": 7257,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/matchanalysis/matchanalysispossessionstats/possessionbargraphlistentry_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 537671989,
  "Size": 1733,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/2dnegotiation/elementprefabs/element_playerexchange_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 573276566,
  "Size": 39887,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/debug/squaditems/squaditems_playerholder_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 619095432,
  "Size": 88776,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/overlays/tutorials/tutorialmenu_screen_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 564933829,
  "Size": 60791,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/play/futlgmeventopponentdetails/futlgmeventsetdifficulty_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 604812486,
  "Size": 17783,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/2dnegotiation/negotiationmenu_screen_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 569485426,
  "Size": 127221,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/careerteamselect/prefabs/trophytitleinternational_item_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 567050512,
  "Size": 795,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/globalprefabs/overlayprefabs_ea/fctile_assets/fctile_variants/fctile_header_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 779182213,
  "Size": 8805,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/onboarding/gameplayobjectives/objectivelistitem_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 532130844,
  "Size": 1006,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/avatarcustomizationhub/originstory/prefabs/playeridentity_prefab_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 545445437,
  "Size": 723,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_squadsplayerswap/pages/steps/tutorial_stepcontent_squadsplayerswap_5_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 580857446,
  "Size": 21831,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/collections/components/subsettile_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 629642585,
  "Size": 4916,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/25telstarrush/overlay_25138/overlay_25138_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 779852409,
  "Size": 5122,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/cranium/widgets/fccranium_craniumeyebrowtextcycler_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 550886504,
  "Size": 88695,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/kickoff/matchtype/prefabs/matchtype_tileprefab_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 541950996,
  "Size": 30409,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/globalprefabs/overlayprefabs_ea/fctile_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 778855480,
  "Size": 8043,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/seriea/overlay_14096/overlay_14096_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 777202557,
  "Size": 15316,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/collections/tid/commonwidget/slider/collection_slider_whighlightcolor_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 625977320,
  "Size": 2536,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/debug/debugmenu/prefab/telstardebugmenulistitem_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 521381081,
  "Size": 3149,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/globalprefabs/overlayprefabs_ea/fctile_assets/fctile_variants/fctile_crest_home_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 779222021,
  "Size": 8525,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/penta/loccommentary/spa_ar/spa_ar_penta_commentary_loccom_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 479598492,
  "Size": 69462,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/cranium/widgets/fccranium_craniumimagecycler_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 549943525,
  "Size": 85718,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_template/sellscreen_template_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 600614170,
  "Size": 11024,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/managerjoboffer/managerjoboffer_screen_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 565339551,
  "Size": 54812,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/conversation_selector/prefabs/conversationoption_pill_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 520802506,
  "Size": 25850,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/careerteamselect/careerteamselectmenu_screen_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 567511197,
  "Size": 66669,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/playeractions/prefabs/actionsdetailitem_wagesplit_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 563380960,
  "Size": 3206,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_sbc/pages/sellscreen_pagespawner_sbc_1_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 602750787,
  "Size": 9340,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_squadstraits/pages/steps/tutorial_stepcontent_squadstraits_1_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 579077069,
  "Size": 2444,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tournamenttree/assets/tile/assets/tournamenttree_tile_outlinehalf_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 599431207,
  "Size": 1287,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/galleryenv/itemgridbuilder/gallery_hub_itemgrid_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 616579864,
  "Size": 86641,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/testtelemetry/telemetrytestprefab_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 533951629,
  "Size": 17282,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tournamenttree/assets/tile/assets/tournamenttree_tile_background_right_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 599436569,
  "Size": 996,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_template/assets/page/assets/sellscreen_stepcontent_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 602411181,
  "Size": 6037,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sfx/arena.sbr",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 497281084,
  "Size": 241,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/worldui/telstarbaseworlduitemplate_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 502662792,
  "Size": 1462,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/speech/loccommentary/spa_mx/spa_mx_loccom_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 438402095,
  "Size": 951314,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_moments/pages/sellscreen_pagespawner_moments_1_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 604016141,
  "Size": 9380,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/pappersonality/pappersonality_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 536388748,
  "Size": 26799,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_template/stepcontent/tutorial_stepcontent_base_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 577790456,
  "Size": 858,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/avatarcustomizationhub/personality/prefabs/fc_playerinforating_position_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 545263282,
  "Size": 1087,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/settingsoverlay/pagination_group_togglevariant_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 522673671,
  "Size": 18675,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/crowdloops/beds_large_germany.sbr",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 766193947,
  "Size": 261,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/music/warmup/eatrax_warmup_demo_audiodata_demo_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 480975846,
  "Size": 376,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/collections/tid/collector/collection_icon_glow_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 626012733,
  "Size": 1221,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/speech/loccommentary/fre_fr/fre_fr_loccom_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 462515664,
  "Size": 962512,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/commonwidgets/spreadsheet/prefabs/fc_spreadsheet_cell_playernamepicture_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 566266722,
  "Size": 1900,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/misc/telstaruipanel_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 517264146,
  "Size": 1091,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/notifications/telstarnotificationbase_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 518691399,
  "Size": 19295,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/debug/futrimeecsplayground_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 620758951,
  "Size": 115205,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/crowdreactions/heckles_uk.sbr",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 757767397,
  "Size": 257,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/galleryenv/galleryenv_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 617064276,
  "Size": 89956,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/legendselection/legendselectionmenu_screen_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 565778248,
  "Size": 69546,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/crowdloops/beds_large_generic.sbr",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 769258817,
  "Size": 261,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/shouts/shouts_large.sbr",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 481286368,
  "Size": 251,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/rivalry/prefabs/rivalry_rewarditem_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 563217496,
  "Size": 2996,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/screens/worldmap/twmscreen/twmcursor_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 511465656,
  "Size": 2368,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/kickoff/prematch/prefabs/prematch_matchsetting_item_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 540743066,
  "Size": 658,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/careerteamselect/prefabs/kitcarousel_item_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 567077053,
  "Size": 878,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_onlinechampions/futsellscreen_onlinechampions_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 603966245,
  "Size": 11491,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_elgm/pages/steps/sellscreen_stepcontent_elgm_2_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 604361070,
  "Size": 1869,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/misc/telstarfocusedblurpanel_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 517477289,
  "Size": 4952,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/playeractions/playeractionsmenu_screen_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 563443152,
  "Size": 86935,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/kickoff/prematch/prefabs/prematch_controllerpreset_item_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 540767644,
  "Size": 959,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/worldui/telstarworlduiinteractionprompt_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 502344615,
  "Size": 12250,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/kickoff/prematch/prefabs/kickoffprematch_matchpreview_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 541309500,
  "Size": 29230,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/galleryenv/shelfgrids/assets/gallery_hub_shelfgrid_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 615622804,
  "Size": 86814,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_expandeditemviews/pages/tutorial_pagespawner_expandeditemviews_1_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 591042797,
  "Size": 94278,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/speech/loccommentary/dut_nl/dut_nl_loccom_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 465528183,
  "Size": 996249,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/common/animatedpitchtextoverlaybase_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 776693344,
  "Size": 1866,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_expandeditemviews/pages/steps/tutorial_stepcontent_expandeditemviews_4_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 592499341,
  "Size": 85390,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/debug/debugmenu/prefab/telstargamemodesdebugview_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 521250858,
  "Size": 3036,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/generic/overlay_9015/overlay_9015_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 779483998,
  "Size": 11561,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/favouriteteam/fc_favouriteteamscreen_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 533435178,
  "Size": 73682,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/collections/subscreens/summaryscreen_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 626312585,
  "Size": 21079,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/hudbuttonprompt_tray_view_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 518991966,
  "Size": 15394,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/screens/ftue/telstarftueavatarselectionview_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 515155044,
  "Size": 41855,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/pappersonality/pappersonality_assets/lock_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 536696595,
  "Size": 4595,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/hud/base/4v1playerscore_clocktimer_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 774853696,
  "Size": 9308,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/debug/debugmenu/prefab/telstaronlinedebugactivitylistitem_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 521247274,
  "Size": 1037,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_loans/pages/tutorial_pagespawner_loans_1_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 588431687,
  "Size": 94544,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/ligaf/overlay_23044/overlay_23044_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 778586835,
  "Size": 16638,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/commonwidgets/spreadsheet/prefabs/fc_spreadsheet_columnbg_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 566252860,
  "Size": 850,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tournamenttree/assets/connector/tournamenttree_connector_straight_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 600460863,
  "Size": 4329,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/screens/countdown/telstarcountdownview_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 516243976,
  "Size": 9300,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_loans/pages/steps/tutorial_stepcontent_loans_2_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 588943340,
  "Size": 85847,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/fctelemetryecs/prefabs/fcexpander_item_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 542886215,
  "Size": 11848,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/cranium/widgets/fccranium_craniumskintoneslider_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 549403229,
  "Size": 114360,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/telstar_actionbutton_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 504428355,
  "Size": 33554,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/kickoff/utils/deprecated_fc_pillbutton_holdtoaccept_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 538718449,
  "Size": 26666,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/careerrealavatarselection/prefabs/realplayerattributestats_item_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 567996009,
  "Size": 945,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/settingsoverlay/ecs_settingsoverlayscreen_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 529386349,
  "Size": 75738,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/overlaywidgets/25_telstarrush/_fullpanel/telstarrush_fullpanel_outrobanner_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 777698844,
  "Size": 3306,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/crowdreactions/heckles_gen.sbr",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 757774379,
  "Size": 258,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_squadsplayerswap/pages/steps/assets/tutorial_squadsplayerswap_playerhead_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 582271257,
  "Size": 1951,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/25telstarrush/overlay_25014/overlay_25014_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 780198331,
  "Size": 6642,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/fctelemetryecs/prefabs/checkbox_fcexample_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 543755433,
  "Size": 9190,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/avatarcustomizationhub/appearance/tattoos/avatar_appearance_tattoos_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 546716263,
  "Size": 43386,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/testthemeassets/testthemeassets_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 533930804,
  "Size": 2615,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/generic/overlay_9015/assets/9015_teamcontentrow_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 779583337,
  "Size": 9527,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_template/stepcontent/tutorial_stepcontent_contextlabel_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 577779263,
  "Size": 898,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/ssf/pa/ssfpa_sb",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 433789997,
  "Size": 306,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/emotewheel/emoteslot_ecsviewprefab_telstarhudviewbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 519443806,
  "Size": 4813,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/sound/speech/loccommentary/por_br/por_br_loccom_brt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 444349483,
  "Size": 978932,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/overlaywidgets/14_seriea/_lowerthird/seriea_lowerthird_contentprefab_singlesub_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 777978901,
  "Size": 8227,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/collections/subscreens/subsetslistscreen_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 626524813,
  "Size": 61674,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/cranium/fccraniumuiroot_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 553289615,
  "Size": 1942193,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/careertype/prefabs/careertypescreen_tile_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 566720037,
  "Size": 14584,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/cranium/widgets/fccranium_craniumvirtualgrid_headitem_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 548010021,
  "Size": 103156,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/misc/telstarblurpanel_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 517548512,
  "Size": 1420,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/crowdloops/beds_common.sbr",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 774187710,
  "Size": 254,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/2dnegotiation/elementprefabs/element_feesum_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 573541107,
  "Size": 50456,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/components/telstarclockandprogressdisplay/telstarclockandprogressdisplay_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 776210919,
  "Size": 5288,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_squadstraits/pages/steps/tutorial_stepcontent_squadstraits_3_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 578521931,
  "Size": 1932,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/oneclicksbc/1csbc_workspace_description_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 611080141,
  "Size": 3905,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/worldui/telstarworlduibuttonprompt_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 502507915,
  "Size": 9651,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/overlaywidgets/25_telstarrush/_fullpanel/telstar_trianglegfx_prefab_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 777764492,
  "Size": 2241,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/overlay_9099_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 778214604,
  "Size": 10851,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/avatarcustomizationhub/personality/prefabs/fc_attributerating_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 545284631,
  "Size": 972,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/crowdreactions/reactions_large_common.sbr",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 714031454,
  "Size": 269,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_playerstyles/pages/steps/tutorial_stepcontent_playerstyles_2_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 584828062,
  "Size": 4952,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/crowdreactions/reactions_large_efig.sbr",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 690233499,
  "Size": 267,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/broadcasting/ecsoverlays/telstar/hud/base/2teamprogressbar_2teamscore_3v3player_clocktimer_ecsviewprefab_presoverlaysbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 775787173,
  "Size": 12808,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/widgets/telstar_icondisplay_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 502802345,
  "Size": 2169,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/tutorials/tutorial_template/stepcontent/tutorial_stepcontent_contextrectangle_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 577745048,
  "Size": 918,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/kickoff/teamselect/prefabs/teamselect_leaguecycler_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 539495099,
  "Size": 20720,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/emotewheel/emoteslot_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 519471800,
  "Size": 4819,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/avatarcustomizationhub/originstory/prefabs/originstory_attribute_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 545451348,
  "Size": 1729,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/avatarcustomizationhub/appearance/avatar_appearanceroot_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 547228585,
  "Size": 51782,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/collections/subscreens/tagsscreen_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 626079274,
  "Size": 32816,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/hud/inworldfootball/inworldfootball_kickprogressbar_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 518863731,
  "Size": 3164,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/fut/screens/sellscreens/sellscreen_sbc/futsellscreen_sbc_ecsviewprefab_futscreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 602787037,
  "Size": 11347,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/debug/kickoff/sideselect/prefabs/kickoffsideselect/fcsideselect_controller_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 540545512,
  "Size": 36688,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/screens/careermode/teamtype/prefabs/teamtypescreen_tile_ecsviewprefab_fescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 561605799,
  "Size": 14532,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globals.toc",
  "Bundle": "win32/fe/telstar/telstardialogs_ecsviewprefab_telstarfescreensbrt",
  "ChunkHex": "0xa3a00de1",
  "ChunkDec": 2745175521,
  "Archive": 1,
  "Offset": 504417346,
  "Size": 2061,
  "ExpectedDir": "superbundlelayout/installpackage_00"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/sound/ssf/pa/wavecollections/bra_street_ssfpa_full_brt",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 91225485,
  "Size": 6788,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/sound/ssf/playercalls/wavecollections/ssf_player_calls_all_ssf_pc_full_brt",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 89321954,
  "Size": 9277,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/ssf_stadium_1003_warehouseext.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 84832349,
  "Size": 265,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/environment_language_japanese.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 89320823,
  "Size": 197,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/ssf_stadium_1035_saopaulo.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 58037657,
  "Size": 261,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/sound/ssf/pa/wavecollections/jap_street_ssfpa_full_brt",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 90583918,
  "Size": 8916,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/crowdloops/beds_venice_beach.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 159606530,
  "Size": 260,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/crowdreactions/reactions_training_spain.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 112583147,
  "Size": 271,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/crowdloops/beds_small_10k_efig.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 160545860,
  "Size": 262,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/environment_language_spanisharg.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 89319680,
  "Size": 199,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/shouts/ucc_spa.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 92648174,
  "Size": 246,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/crowdloops/ambience_horns.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 177305236,
  "Size": 257,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/sound/speech/announcer/announcer_full_sb",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 92485166,
  "Size": 366,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/shouts/ucc_fre.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 96910477,
  "Size": 246,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/ssf_stadium_1075_venicecourt.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 42536457,
  "Size": 264,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/sound/speech/locannouncer/announcer_dut/announcer_dut_announcer_brt",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 92249184,
  "Size": 7894,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/ssf_stadium_1042_artfest.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 49865692,
  "Size": 260,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/ssf_stadium_1021_mexicocity.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 68078911,
  "Size": 263,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/crowdloops/beds_fifa19_coldopen.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 177078368,
  "Size": 263,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/sound/ssf/pa/wavecollections/ara_street_ssfpa_full_brt",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 91577589,
  "Size": 6424,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/sound/ssf/pa/wavecollections/ger_street_ssfpa_full_brt",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 90909839,
  "Size": 466,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/crowdloops/beds_small_10k_latin_and_spain.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 159624358,
  "Size": 273,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/crowdloops/beds_large_na.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 165102509,
  "Size": 256,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/ssf_stadium_1012_rome.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 78420797,
  "Size": 257,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/crowdreactions/reactions_small_uk.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 112586301,
  "Size": 265,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/content/common/configs/bundles/globalsfull",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 177387324,
  "Size": 2179,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/sound/ssf/pa/wavecollections/bra_pro_ssfpa_full_brt",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 91262280,
  "Size": 6587,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/ssf_stadium_1001_tokyorooftop.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 86285499,
  "Size": 265,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/sound/ssf/pa/wavecollections/arg_pro_ssfpa_full_brt",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 91421102,
  "Size": 6587,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/sound/ssf/pa/wavecollections/mex_all_ssfpa_full_brt",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 90464014,
  "Size": 22467,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/shouts/ucc_jpn.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 94305892,
  "Size": 246,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/ssf_stadium_1018_paris.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 72898784,
  "Size": 258,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/ssf_crowdbank_profutsal.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 89317391,
  "Size": 191,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/shouts/ucc_bra.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 102209035,
  "Size": 246,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/ssf_stadium_1019_dubai.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 71537071,
  "Size": 258,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/sound/ssf/pa/wavecollections/ger_pro_ssfpa_full_brt",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 90911776,
  "Size": 6587,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/ssf_stadium_1037_future.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 56675943,
  "Size": 259,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/ssf_crowdbank_pickup_small.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 89317962,
  "Size": 194,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/ssf_stadium_1004_riofavela.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 83541726,
  "Size": 262,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/ssf_stadium_1010_amsterdam.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 80608096,
  "Size": 262,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/ssf_stadium_1034_parisonboarding.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 59399374,
  "Size": 268,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/ssf_stadium_1046_musqueam.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 47082721,
  "Size": 261,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/crowdreactions/reactions_futsal_latin_and_spain.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 159575456,
  "Size": 279,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/crowdreactions/reactions_small_efig.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 136475915,
  "Size": 267,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/ssf_stadium_1024_sydney.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 63719486,
  "Size": 259,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/ssf_stadium_1015_miami.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 75514522,
  "Size": 258,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/ssf_stadium_1025_winter.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 62529860,
  "Size": 259,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/ssf_stadium_1000_warehouseint.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 87894273,
  "Size": 265,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/ssf_stadium_1022_milan.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 66625774,
  "Size": 258,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/ssf_stadium_1039_marsbase.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 54225116,
  "Size": 261,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/sound/ssf/pa/wavecollections/jap_pro_ssfpa_full_brt",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 90630895,
  "Size": 451,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/sound/ssf/pa/wavecollections/ita_all_ssfpa_full_brt",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 90793650,
  "Size": 21815,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/crowdreactions/goals_small_20_spain.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 159588796,
  "Size": 267,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/fifa/movies/moviesfull_sba",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 112308051,
  "Size": 10555,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/sound/ssf/pa/wavecollections/ara_all_ssfpa_full_brt",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 91646397,
  "Size": 25645,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/crowdloops/beds_large_afr.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 174929290,
  "Size": 257,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/crowdloops/ambience_small_20_uk.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 177079890,
  "Size": 263,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/sound/ssf/pa/wavecollections/fre_all_ssfpa_full_brt",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 91105631,
  "Size": 22467,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/shouts/shouts_small_20.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 103919585,
  "Size": 254,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/sound/speech/locannouncer/announcer_por/announcer_por_announcer_brt",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 92013390,
  "Size": 7442,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/sound/ssf/pa/wavecollections/ita_street_ssfpa_full_brt",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 90753938,
  "Size": 7020,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/sound/ssf/pa/wavecollections/mex_pro_ssfpa_full_brt",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 90462096,
  "Size": 451,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/ssf_stadium_1038_footballroyalty.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 55394858,
  "Size": 268,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/sound/ssf/pa/wavecollections/arg_all_ssfpa_full_brt",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 91457411,
  "Size": 22467,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/crowdreactions/reactions_training_uk.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 112580382,
  "Size": 268,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/sfx/arena_na.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 109380148,
  "Size": 244,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/crowdreactions/fansathome_bank.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 159605967,
  "Size": 194,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/sound/ssf/pa/wavecollections/bra_all_ssfpa_full_brt",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 91298804,
  "Size": 22467,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/environment_language_dutch.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 89321391,
  "Size": 194,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/ssf_stadium_1040_blockparty.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 52771970,
  "Size": 263,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/sound/ssf/pa/wavecollections/spa_all_ssfpa_full_brt",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 90304286,
  "Size": 22657,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/crowdreactions/goals_small.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 159595430,
  "Size": 258,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/ssf_stadium_1011_buenosaires.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 79418459,
  "Size": 264,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/sound/ssf/pa/wavecollections/fre_street_ssfpa_full_brt",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 91067137,
  "Size": 6788,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/sound/ssf/pa/wavecollections/ger_all_ssfpa_full_brt",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 90948227,
  "Size": 22231,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/sound/ssf/pa/wavecollections/ara_pro_ssfpa_full_brt",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 91612093,
  "Size": 6235,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/sound/speech/announcer/announcer_00_eng3/announcer_eng3_announcer_brt",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 92486754,
  "Size": 7076,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/crowdloops/beds_small_common.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 159608063,
  "Size": 260,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/shouts/ucc_ara.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 103033214,
  "Size": 246,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/crowdloops/beds_small_20_uk.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 159609596,
  "Size": 259,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/shouts/shouts_small_10k.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 103958034,
  "Size": 255,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/ssf_crowdbank_party.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 89319117,
  "Size": 187,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/shouts/ucc_ita.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 95176391,
  "Size": 246,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/ssf_stadium_1074_warehouseint2.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 43989605,
  "Size": 266,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/ssf_stadium_1076_capetown.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 41330107,
  "Size": 261,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/sound/ssf/pa/wavecollections/arg_street_ssfpa_full_brt",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 91419165,
  "Size": 466,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/crowdreactions/reactions_small_latin_and_spain.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 112588387,
  "Size": 278,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/ssf_stadium_1005_newyork.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 82180009,
  "Size": 260,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/crowdreactions/goals_small_venice.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 159577665,
  "Size": 265,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/sound/ssf/pa/wavecollections/jap_all_ssfpa_full_brt",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 90632813,
  "Size": 22657,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/ssf_stadium_1023_parisstreets.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 65172624,
  "Size": 265,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/sound/ssf/pa/wavecollections/mex_street_ssfpa_full_brt",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 90425445,
  "Size": 6788,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/crowdreactions/reactions_futsal_north_america.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 159570323,
  "Size": 277,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/sound/speech/locannouncer/announcer_trk/announcer_trk_announcer_brt",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 91782818,
  "Size": 7894,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/environment_language_portugese.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 89320252,
  "Size": 198,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/sound/ssf/pa/wavecollections/ita_pro_ssfpa_full_brt",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 90791732,
  "Size": 451,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/shouts/ucc_ger.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 96025930,
  "Size": 246,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/ssf_stadium_1041_beach.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 51318833,
  "Size": 258,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/shouts/ucc_mex.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 93472801,
  "Size": 246,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/ssf_stadium_1017_lagos.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 74351921,
  "Size": 258,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/ssf_stadium_1013_london.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 76967659,
  "Size": 259,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/ssf_stadium_1045_xlstadium.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 48444439,
  "Size": 262,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/crowdreactions/goals_small_20_uk.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 159582167,
  "Size": 264,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/ssf_stadium_1048_barcelona.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 45721000,
  "Size": 262,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/ssf_stadium_1033_berlingym.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 60852531,
  "Size": 262,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/sound/ssf/pa/wavecollections/spa_pro_ssfpa_full_brt",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 90302368,
  "Size": 451,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/ssf_stadium_408_practicearena.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 40187323,
  "Size": 265,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/crowdreactions/reactions_small_common.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 159568773,
  "Size": 269,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/shouts/ucc_eng.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 97803616,
  "Size": 246,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/sound/ssf/pa/wavecollections/spa_street_ssfpa_full_brt",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 90254292,
  "Size": 9164,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/ssf_crowdbank_pickup_large.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 89318539,
  "Size": 194,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/crowdloops/ambience_afr.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 177378394,
  "Size": 255,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/sound/ssf/pa/wavecollections/fre_pro_ssfpa_full_brt",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 91103713,
  "Size": 451,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/ssf/ssf_stadium_1020_voltahub.sbr",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 69928305,
  "Size": 261,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 },
 {
  "Toc": "globalsfull.toc",
  "Bundle": "win32/sound/ssf/pa/ssfpa_full_sb",
  "ChunkHex": "0xa3a00de6",
  "ChunkDec": 2745175526,
  "Archive": 1,
  "Offset": 91781454,
  "Size": 176,
  "ExpectedDir": "superbundlelayout/installpackage_07"
 }
]
'@

# Frostbite native DB state (used by the layout.toc parser below)
$script:DbData = $null
$script:DbPos = 0

function Write-Step {
    param([string]$Message)
    Write-Host "==> $Message" -ForegroundColor Cyan
}

function Write-Ok {
    param([string]$Message)
    Write-Host "[OK] $Message" -ForegroundColor Green
}

function Write-FailLine {
    param([string]$Message)
    Write-Host "[FAIL] $Message" -ForegroundColor Red
}

# --------------------------------------------------------------------------------------------
# Data-root discovery
# --------------------------------------------------------------------------------------------
function Resolve-DataRootCandidate {
    param([string]$Candidate)
    if ([string]::IsNullOrWhiteSpace($Candidate)) { return $null }
    $Candidate = $Candidate.Trim().Trim('"').Trim()
    if ($Candidate -match '(?i)-DataRoot\s+(.+)$') {
        $rest = $Matches[1].Trim()
        if ($rest.StartsWith('"')) {
            $endQuote = $rest.IndexOf('"', 1)
            if ($endQuote -gt 0) { $rest = $rest.Substring(1, $endQuote - 1) }
        } else {
            $rest = ($rest -replace '\s+-(PreflightOnly|OutputRoot)(\s.*)?$', '').Trim()
        }
        $Candidate = $rest.Trim().Trim('"').Trim()
    }
    $full = $null
    try { $full = [System.IO.Path]::GetFullPath($Candidate) } catch { return $null }
    if (Test-Path -LiteralPath $full -PathType Leaf) {
        if ([System.IO.Path]::GetFileName($full) -ieq 'layout.toc') {
            $full = [System.IO.Path]::GetDirectoryName($full)
        } else { return $null }
    }
    foreach ($sub in @($full, (Join-Path $full 'Data'))) {
        $layoutPath = Join-Path $sub 'layout.toc'
        $win32Path  = Join-Path $sub 'Win32'
        if ((Test-Path -LiteralPath $layoutPath -PathType Leaf) -and (Test-Path -LiteralPath $win32Path -PathType Container)) {
            return $sub
        }
    }
    return $null
}

function Get-SteamLibraryPaths {
    $roots = New-Object System.Collections.ArrayList
    $regProps = @(
        @{ Path = 'HKCU:\Software\Valve\Steam'; Name = 'SteamPath' },
        @{ Path = 'HKLM:\SOFTWARE\WOW6432Node\Valve\Steam'; Name = 'InstallPath' },
        @{ Path = 'HKLM:\SOFTWARE\Valve\Steam'; Name = 'InstallPath' }
    )
    foreach ($rp in $regProps) {
        try {
            $val = (Get-ItemProperty -Path $rp.Path -Name $rp.Name -ErrorAction Stop).($rp.Name)
            if ($val -and -not $roots.Contains([string]$val)) { [void]$roots.Add([string]$val) }
        } catch { }
    }
    $libraries = New-Object System.Collections.ArrayList
    foreach ($steamRoot in @($roots)) {
        if (-not $libraries.Contains($steamRoot)) { [void]$libraries.Add($steamRoot) }
        $vdf = Join-Path (Join-Path $steamRoot 'config') 'libraryfolders.vdf'
        if (Test-Path -LiteralPath $vdf -PathType Leaf) {
            try {
                $raw = [System.IO.File]::ReadAllText($vdf)
                foreach ($m in [regex]::Matches($raw, '"path"\s+"([^"]+)"')) {
                    $lib = $m.Groups[1].Value.Replace('\\', '\')
                    if (-not $libraries.Contains($lib)) { [void]$libraries.Add($lib) }
                }
            } catch { }
        }
    }
    return @($libraries)
}

function Find-DataRootInSteamLibraries {
    foreach ($lib in @(Get-SteamLibraryPaths)) {
        $steamapps = Join-Path $lib 'steamapps'
        if (-not (Test-Path -LiteralPath $steamapps -PathType Container)) { continue }
        $commonDir = Join-Path $steamapps 'common'
        # 1) appmanifest_*.acf: match by the manifest "name" field (verified afterwards by layout.toc)
        $acfs = @(Get-ChildItem -LiteralPath $steamapps -Filter 'appmanifest_*.acf' -File -ErrorAction SilentlyContinue)
        foreach ($acf in $acfs) {
            try {
                $raw = [System.IO.File]::ReadAllText($acf.FullName)
                $nameMatch = [regex]::Match($raw, '"name"\s+"([^"]+)"')
                $dirMatch  = [regex]::Match($raw, '"installdir"\s+"([^"]+)"')
                if ($nameMatch.Success -and $dirMatch.Success -and ($nameMatch.Groups[1].Value -match 'EA SPORTS FC|FC\s*27')) {
                    $candidate = Join-Path $commonDir $dirMatch.Groups[1].Value
                    $resolved = Resolve-DataRootCandidate $candidate
                    if ($resolved) { return $resolved }
                }
            } catch { }
        }
        # 2) folder-name scan inside steamapps\common (still verified by layout.toc afterwards)
        if (Test-Path -LiteralPath $commonDir -PathType Container) {
            $dirs = @(Get-ChildItem -LiteralPath $commonDir -Directory -ErrorAction SilentlyContinue |
                      Where-Object { $_.Name -match 'EA SPORTS FC|FC\s*27' })
            foreach ($d in $dirs) {
                $resolved = Resolve-DataRootCandidate $d.FullName
                if ($resolved) { return $resolved }
            }
        }
    }
    return $null
}

function Find-DataRootInGamesFolders {
    try { $drives = [System.IO.DriveInfo]::GetDrives() } catch { return $null }
    foreach ($drive in @($drives)) {
        if ($drive.DriveType -ne [System.IO.DriveType]::Fixed) { continue }
        foreach ($baseName in @('Games', 'EA Games')) {
            $base = Join-Path $drive.RootDirectory.FullName $baseName
            if (-not (Test-Path -LiteralPath $base -PathType Container)) { continue }
            $subs = @(Get-ChildItem -LiteralPath $base -Directory -ErrorAction SilentlyContinue)
            foreach ($sub in $subs) {
                $resolved = Resolve-DataRootCandidate $sub.FullName
                if ($resolved) { return $resolved }
                $subs2 = @(Get-ChildItem -LiteralPath $sub.FullName -Directory -ErrorAction SilentlyContinue)
                foreach ($sub2 in $subs2) {
                    $resolved2 = Resolve-DataRootCandidate $sub2.FullName
                    if ($resolved2) { return $resolved2 }
                }
            }
        }
    }
    return $null
}

function Find-DataRoot {
    if ($DataRoot) {
        $resolved = Resolve-DataRootCandidate $DataRoot
        if ($resolved) { return $resolved }
        throw "The given -DataRoot '$DataRoot' is not an FC 27 Data folder (it must contain layout.toc and a Win32 subfolder, or be the game folder containing Data)."
    }
    if ($env:FC27_DATA_ROOT) {
        $resolved = Resolve-DataRootCandidate $env:FC27_DATA_ROOT
        if ($resolved) { return $resolved }
        throw "Environment variable FC27_DATA_ROOT='$env:FC27_DATA_ROOT' is not an FC 27 Data folder."
    }
    # Ancestors of the script folder and of the current folder
    $starts = @()
    if ($PSScriptRoot) { $starts += $PSScriptRoot }
    try { $starts += (Get-Location).Path } catch { }
    foreach ($start in @($starts)) {
        $current = $start
        for ($i = 0; $i -lt 8 -and $current; $i++) {
            $resolved = Resolve-DataRootCandidate $current
            if ($resolved) { return $resolved }
            $parent = [System.IO.Path]::GetDirectoryName($current)
            if (-not $parent -or $parent -eq $current) { break }
            $current = $parent
        }
    }
    $steamResolved = Find-DataRootInSteamLibraries
    if ($steamResolved) { return $steamResolved }
    $gamesResolved = Find-DataRootInGamesFolders
    if ($gamesResolved) { return $gamesResolved }

    # Fallback: ask once (the user can drag the Data folder into this window)
    while ($true) {
        $answer = Read-Host 'Paste ONLY the Data folder path and press Enter, e.g. C:\Games\EA Sports FC 27\Data (a whole RUN_EXTRACT.bat command also works), or Enter to abort'
        if ([string]::IsNullOrWhiteSpace($answer)) { throw 'Aborted: no FC 27 Data folder was provided.' }
        $resolved = Resolve-DataRootCandidate $answer.Trim()
        if ($resolved) { return $resolved }
        Write-Warning 'That is not an FC 27 Data folder. Try again.'
    }
}

# --------------------------------------------------------------------------------------------
# Frostbite native DB parser (same format as layout.toc) - validation + chunk->directory map
# --------------------------------------------------------------------------------------------
function Read-DbByte {
    if ($script:DbPos -ge $script:DbData.Length) { throw "layout.toc DB: unexpected end of file at $($script:DbPos)." }
    $b = [int]$script:DbData[$script:DbPos]
    $script:DbPos = $script:DbPos + 1
    return $b
}

function Read-DbVarint {
    [long]$value = 0
    [int]$shift = 0
    while ($true) {
        $b = Read-DbByte
        if ($shift -gt 56) { throw 'layout.toc DB: varint is too long.' }
        $value = $value -bor ([long]($b -band 127) -shl $shift)
        if (($b -band 128) -eq 0) { return $value }
        $shift += 7
    }
}

function Read-DbCString {
    $start = $script:DbPos
    $end = $start
    while ($end -lt $script:DbData.Length -and $script:DbData[$end] -ne 0) { $end = $end + 1 }
    if ($end -ge $script:DbData.Length) { throw "layout.toc DB: unterminated string at $start." }
    $text = [System.Text.Encoding]::GetEncoding(28591).GetString($script:DbData, $start, $end - $start)
    $script:DbPos = $end + 1
    return $text
}

function Get-DbFixedSize {
    param([int]$Type)
    switch ($Type) {
        6 { return 1 }
        8 { return 4 }
        11 { return 4 }
        9 { return 8 }
        12 { return 8 }
        15 { return 16 }
        16 { return 20 }
        default { return $null }
    }
}

function Read-DbNode {
    param([int]$Depth)
    $tag = Read-DbByte
    $type = $tag -band 31
    $node = [PSCustomObject]@{ Type = $type; Named = $false; Name = ''; Payload = $null; Children = @() }
    if ($type -eq 0) { return $node }
    $node.Named = (($tag -band 128) -eq 0)
    if ($node.Named) { $node.Name = Read-DbCString }
    if ($type -eq 1 -or $type -eq 2) {
        if ($Depth -ge 64) { throw 'layout.toc DB: containers nest too deep.' }
        $size = Read-DbVarint
        $endPos = $script:DbPos + $size
        if ($endPos -gt $script:DbData.Length) { throw "layout.toc DB: container '$($node.Name)' runs past end of file." }
        $children = @()
        while ($script:DbPos -lt $endPos) {
            $child = Read-DbNode ($Depth + 1)
            if ($child.Type -eq 0) { break }
            $children += $child
        }
        if ($script:DbPos -ne $endPos) { throw "layout.toc DB: container '$($node.Name)' length mismatch (pos=$($script:DbPos), end=$endPos)." }
        $node.Children = $children
    } elseif ($type -eq 7 -or $type -eq 19) {
        $size = [int](Read-DbVarint)
        if (($script:DbPos + $size) -gt $script:DbData.Length) { throw "layout.toc DB: blob '$($node.Name)' is truncated." }
        $payload = New-Object -TypeName 'byte[]' -ArgumentList $size
        if ($size -gt 0) { [System.Array]::Copy($script:DbData, $script:DbPos, $payload, 0, $size) }
        $script:DbPos += $size
        $node.Payload = $payload
    } else {
        $size = Get-DbFixedSize $type
        if ($null -eq $size) { throw "layout.toc DB: unsupported value type $type at $($script:DbPos)." }
        if (($script:DbPos + $size) -gt $script:DbData.Length) { throw "layout.toc DB: fixed value '$($node.Name)' is truncated." }
        $payload = New-Object -TypeName 'byte[]' -ArgumentList $size
        [System.Array]::Copy($script:DbData, $script:DbPos, $payload, 0, $size)
        $script:DbPos += $size
        $node.Payload = $payload
    }
    return $node
}

function Get-NodeField {
    param($Node, [string]$Key)
    if ($null -eq $Node) { return $null }
    foreach ($child in @($Node.Children)) {
        if ($child.Named -and $child.Name -eq $Key) { return $child }
    }
    return $null
}

function Get-NodeText {
    param($Node)
    if ($null -eq $Node -or $null -eq $Node.Payload) { return $null }
    $len = $Node.Payload.Length
    if ($len -gt 0 -and $Node.Payload[$len - 1] -eq 0) { $len = $len - 1 }
    if ($len -le 0) { return '' }
    return [System.Text.Encoding]::GetEncoding(28591).GetString($Node.Payload, 0, $len)
}

function Parse-LayoutToc {
    param([string]$LayoutPath)
    $bytes = [System.IO.File]::ReadAllBytes($LayoutPath)
    if ($bytes.Length -le 0x22C) { throw "layout.toc is too small ($($bytes.Length) bytes)." }
    if (-not ($bytes[0] -eq 0 -and $bytes[1] -eq 0xD1 -and $bytes[2] -eq 0xCE -and $bytes[3] -eq 0x01)) {
        throw 'layout.toc: invalid envelope magic (expected 00 D1 CE 01).'
    }
    $script:DbData = $bytes
    $script:DbPos = 0x22C
    $root = Read-DbNode 0
    if ($script:DbPos -ne $bytes.Length) {
        throw "layout.toc: root DB node ended at $($script:DbPos) but the file is $($bytes.Length) bytes (trailing data) - validation failed."
    }
    $manifest = Get-NodeField $root 'installManifest'
    if ($null -eq $manifest) { throw 'layout.toc: installManifest node not found.' }
    $chunksNode = Get-NodeField $manifest 'installChunks'
    if ($null -eq $chunksNode -or $chunksNode.Type -ne 1) { throw 'layout.toc: installManifest.installChunks (list) not found.' }
    $map = @{}
    foreach ($entry in @($chunksNode.Children)) {
        $pNode = Get-NodeField $entry 'persistentIndex'
        if ($null -eq $pNode) { continue }
        if ($pNode.Type -ne 8 -or $null -eq $pNode.Payload -or $pNode.Payload.Length -ne 4) {
            throw 'layout.toc: persistentIndex is not a 4-byte integer node.'
        }
        $index = [long][System.BitConverter]::ToUInt32($pNode.Payload, 0)
        $name = Get-NodeText (Get-NodeField $entry 'name')
        $installBundle = Get-NodeText (Get-NodeField $entry 'installBundle')
        $directory = ''
        if ($name) { $directory = $name }
        elseif ($installBundle) {
            if ($installBundle.StartsWith('Win32/')) { $directory = $installBundle.Substring(6) } else { $directory = $installBundle }
        }
        if ([string]::IsNullOrWhiteSpace($directory)) { throw "layout.toc: chunk $index has an empty archive directory." }
        $key = [string]$index
        if ($map.ContainsKey($key)) { throw "layout.toc: duplicate persistentIndex $index." }
        $map[$key] = $directory
    }
    $superBundlesNode = Get-NodeField $root 'superBundles'
    $superCount = 0
    if ($null -ne $superBundlesNode) { $superCount = @($superBundlesNode.Children).Count }
    return [PSCustomObject]@{
        ChunkDirByIndex = $map
        SuperBundleCount = $superCount
        InstallChunkCount = @($chunksNode.Children).Count
        FileSize = $bytes.Length
    }
}

# --------------------------------------------------------------------------------------------
# CAS archive resolution (directory from layout.toc; file number = archive number)
# --------------------------------------------------------------------------------------------
function Get-CasArchiveFile {
    param([string]$ResolvedDataRoot, [string]$RelativeDir, [long]$ArchiveNumber)
    $relPath = ($RelativeDir -split '/') -join [System.IO.Path]::DirectorySeparatorChar
    $folder = Join-Path (Join-Path $ResolvedDataRoot 'Win32') $relPath
    if (-not (Test-Path -LiteralPath $folder -PathType Container)) {
        throw "Archive folder not found: $folder"
    }
    $byNumber = @{}
    $found = @(Get-ChildItem -LiteralPath $folder -Filter '*.cas' -File -ErrorAction Stop)
    foreach ($file in $found) {
        if ($file.BaseName -match '(\d+)$') {
            $num = [long]$Matches[1]
            if ($byNumber.ContainsKey([string]$num)) { throw "Duplicate archive number $num in folder: $folder" }
            $byNumber[[string]$num] = $file.FullName
        }
    }
    $key = [string]$ArchiveNumber
    if (-not $byNumber.ContainsKey($key)) {
        $available = (@($byNumber.Keys) | Sort-Object) -join ', '
        throw "Archive number $ArchiveNumber not found in folder '$folder'. Available archive numbers: $available"
    }
    return $byNumber[$key]
}

# --------------------------------------------------------------------------------------------
# Reporting
# --------------------------------------------------------------------------------------------
function New-ResultRow {
    param($Slice, [int]$Index, [string]$Status, [long]$ActualSize, [string]$Hash, [string]$ErrorText, [string]$OutputFile, [string]$ArchivePath, [string]$DirRel)
    $archiveFileName = ''
    if ($ArchivePath) { $archiveFileName = [System.IO.Path]::GetFileName($ArchivePath) }
    return [PSCustomObject]@{
        Index       = $Index
        TocFile     = [string]$Slice.Toc
        Bundle      = [string]$Slice.Bundle
        ChunkHex    = [string]$Slice.ChunkHex
        ChunkDec    = [long]$Slice.ChunkDec
        ChunkDir    = $DirRel
        Archive     = [long]$Slice.Archive
        ArchiveFile = $archiveFileName
        ArchivePath = $ArchivePath
        Offset      = [long]$Slice.Offset
        StoredSize  = [long]$Slice.Size
        ActualSize  = $ActualSize
        OutputFile  = $OutputFile
        SHA256      = $Hash
        Status      = $Status
        Error       = $ErrorText
    }
}

function Write-Reports {
    param(
        [object[]]$Results,
        $LayoutInfo,
        [string]$ResolvedDataRoot,
        [string]$ResolvedOutputRoot,
        [string]$Mode,
        [string]$ZipPath,
        [string]$FailureText
    )
    $csvPath = Join-Path $ResolvedOutputRoot 'extraction_report.csv'
    $txtPath = Join-Path $ResolvedOutputRoot 'extraction_report.txt'
    $rows = @($Results)
    if ($rows.Count -gt 0) {
        $rows | Export-Csv -LiteralPath $csvPath -NoTypeInformation -Encoding UTF8
    } else {
        '' | Set-Content -LiteralPath $csvPath -Encoding UTF8
    }
    $expectedTotal = [long]0
    foreach ($r in $rows) { $expectedTotal += [long]$r.StoredSize }
    $okCount = @($rows | Where-Object { $_.Status -eq 'SUCCESS' }).Count
    $lines = New-Object System.Collections.ArrayList
    [void]$lines.Add('EA SPORTS FC 27 - 984 manifest slices extraction report')
    [void]$lines.Add('')
    [void]$lines.Add("Mode / result : $Mode")
    [void]$lines.Add("Data folder   : $ResolvedDataRoot")
    [void]$lines.Add("Output folder : $ResolvedOutputRoot")
    if ($LayoutInfo) {
        [void]$lines.Add("layout.toc    : $($LayoutInfo.FileSize) bytes; validation OK (root DB node ends exactly at EOF); installChunks=$($LayoutInfo.InstallChunkCount); superBundles=$($LayoutInfo.SuperBundleCount)")
    }
    [void]$lines.Add("Slices        : $($rows.Count) total; SUCCESS=$okCount")
    [void]$lines.Add("Expected bytes: $expectedTotal (sum of stored sizes)")
    if ($ZipPath) { [void]$lines.Add("ZIP           : $ZipPath") } else { [void]$lines.Add('ZIP           : NOT created') }
    if ($FailureText) {
        [void]$lines.Add('')
        [void]$lines.Add("Failure detail:")
        [void]$lines.Add($FailureText)
    }
    [void]$lines.Add('')
    [void]$lines.Add('Per-slice detail (see extraction_report.csv for the full table):')
    foreach ($r in $rows) {
        [void]$lines.Add(("{0:D3} [{1}] chunk={2} archive={3} offset={4} stored={5} actual={6} file={7}" -f [int]$r.Index, $r.Status, $r.ChunkHex, $r.Archive, $r.Offset, $r.StoredSize, $r.ActualSize, $r.OutputFile))
    }
    [System.IO.File]::WriteAllLines($txtPath, [string[]]$lines.ToArray(), [System.Text.Encoding]::UTF8)
    return @{ Csv = $csvPath; Txt = $txtPath }
}

function Get-SliceOutputFileName {
    param($Slice, [int]$Index)
    $leaf = ([string]$Slice.Bundle -split '/')[-1]
    $leaf = $leaf -replace '[^A-Za-z0-9._-]', '_'
    $tocShort = ([string]$Slice.Toc) -replace '\.toc$', ''
    $name = '{0:D3}__{1}__{2}.bin' -f $Index, $tocShort, $leaf
    if ($name.Length -gt 180) { $name = $name.Substring(0, 180) + '.bin' }
    return $name
}

# --------------------------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------------------------
$script:Results = @()
$LayoutInfo = $null
$ResolvedDataRoot = $null
$ResolvedOutputRoot = $null
$ReportPaths = $null

try {
    # Windows PowerShell 5.1: ConvertFrom-Json returns a top-level JSON array as ONE
    # object, so @(... | ConvertFrom-Json) would count it as 1. Assign first, then wrap.
    $parsedSlices = $script:SliceDataJson | ConvertFrom-Json
    $slices = @($parsedSlices)
    if ($slices.Count -ne 984) { throw "Embedded slice table must contain exactly 984 entries, found $($slices.Count)." }

    Write-Host "FC27 slice extractor v$($script:ExtractorVersion) (984 slices)"
    $extraArgs = @($args)
    if ($extraArgs.Count -gt 0) {
        $DataRoot = ((@($DataRoot) + $extraArgs) -join ' ').Trim()
        Write-Host "Received DataRoot (joined): $DataRoot"
    }
    Write-Step 'Locating FC 27 Data folder...'
    $ResolvedDataRoot = Find-DataRoot
    Write-Ok "Data folder: $ResolvedDataRoot"

    if ($OutputRoot) {
        $ResolvedOutputRoot = [System.IO.Path]::GetFullPath($OutputRoot)
    } else {
        $baseDir = if ($PSScriptRoot) { $PSScriptRoot } else { (Get-Location).Path }
        $ResolvedOutputRoot = Join-Path $baseDir 'FC27_Stage3_Output'
    }
    $dataFull = [System.IO.Path]::GetFullPath($ResolvedDataRoot).TrimEnd('\', '/')
    $outFull = [System.IO.Path]::GetFullPath($ResolvedOutputRoot).TrimEnd('\', '/')
    if ($outFull.StartsWith($dataFull + '\') -or $outFull.StartsWith($dataFull + '/')) {
        throw 'Output folder must be outside the game Data folder.'
    }
    New-Item -ItemType Directory -Path $ResolvedOutputRoot -Force | Out-Null
    $slicesDir = Join-Path $ResolvedOutputRoot 'slices'

    Write-Step 'Validating layout.toc and resolving chunk directories...'
    $LayoutInfo = Parse-LayoutToc (Join-Path $ResolvedDataRoot 'layout.toc')
    Write-Ok "layout.toc valid: $($LayoutInfo.FileSize) bytes, $($LayoutInfo.InstallChunkCount) install chunks, $($LayoutInfo.SuperBundleCount) superbundles."

    # Expected directory per chunk (from the supplied, verified layout.toc). A mismatch stops everything.
    $expectedDirByChunk = @{}
    foreach ($s in $slices) {
        $ck = [string][long]$s.ChunkDec
        if ($expectedDirByChunk.ContainsKey($ck) -and $expectedDirByChunk[$ck] -ne [string]$s.ExpectedDir) {
            throw "Internal slice table inconsistency for chunk $ck."
        }
        $expectedDirByChunk[$ck] = [string]$s.ExpectedDir
    }
    foreach ($ck in @($expectedDirByChunk.Keys)) {
        if (-not $LayoutInfo.ChunkDirByIndex.ContainsKey($ck)) {
            throw "layout.toc does not contain chunk $ck required by the slice table. Extraction stopped."
        }
        $actualDir = [string]$LayoutInfo.ChunkDirByIndex[$ck]
        if ($actualDir -ne $expectedDirByChunk[$ck]) {
            throw "Chunk $ck directory mismatch: layout.toc says '$actualDir', slice table expects '$($expectedDirByChunk[$ck])'. Extraction stopped."
        }
        Write-Ok "Chunk $ck -> Win32/$actualDir"
    }

    Write-Step 'Preflight: resolving archives and checking every offset...'
    $archiveInfoByKey = @{}
    $preflightErrors = New-Object System.Collections.ArrayList
    $seenKeys = @{}
    foreach ($s in $slices) {
        $key = '{0}|{1}' -f [long]$s.ChunkDec, [long]$s.Archive
        if ($seenKeys.ContainsKey($key)) { continue }
        $seenKeys[$key] = $true
        $dirRel = [string]$LayoutInfo.ChunkDirByIndex[[string][long]$s.ChunkDec]
        try {
            $archivePath = Get-CasArchiveFile $ResolvedDataRoot $dirRel ([long]$s.Archive)
            $archiveInfoByKey[$key] = @{ Path = $archivePath; Length = (Get-Item -LiteralPath $archivePath).Length; DirRel = $dirRel }
            Write-Ok "Archive chunk=$([string]$s.ChunkHex) #$([long]$s.Archive): $archivePath ($( (Get-Item -LiteralPath $archivePath).Length ) bytes)"
        } catch {
            [void]$preflightErrors.Add($_.Exception.Message)
        }
    }
    $sliceErrorByIndex = @{}
    for ($i = 0; $i -lt $slices.Count; $i++) {
        $s = $slices[$i]
        $key = '{0}|{1}' -f [long]$s.ChunkDec, [long]$s.Archive
        if (-not $archiveInfoByKey.ContainsKey($key)) { continue }
        $end = [long]$s.Offset + [long]$s.Size
        $archiveLen = [long]$archiveInfoByKey[$key].Length
        if ([long]$s.Offset -lt 0 -or [long]$s.Size -le 0 -or $end -gt $archiveLen) {
            $msg = "Slice #$($i + 1) ($($s.Bundle)): offset $($s.Offset) + size $($s.Size) = $end exceeds archive length $archiveLen."
            $sliceErrorByIndex[[string]($i + 1)] = $msg
            [void]$preflightErrors.Add($msg)
        }
    }
    if ($preflightErrors.Count -gt 0) {
        for ($i = 0; $i -lt $slices.Count; $i++) {
            $s = $slices[$i]
            $key = '{0}|{1}' -f [long]$s.ChunkDec, [long]$s.Archive
            $archPath = ''; $dirRel = ''
            if ($archiveInfoByKey.ContainsKey($key)) { $archPath = $archiveInfoByKey[$key].Path; $dirRel = $archiveInfoByKey[$key].DirRel }
            if ($sliceErrorByIndex.ContainsKey([string]($i + 1))) {
                $script:Results += New-ResultRow $s ($i + 1) 'PREFLIGHT_FAILED' 0 '' $sliceErrorByIndex[[string]($i + 1)] '' $archPath $dirRel
            } else {
                $script:Results += New-ResultRow $s ($i + 1) 'NOT_RUN' 0 '' 'Preflight failed; extraction was not started.' '' $archPath $dirRel
            }
        }
        $null = Write-Reports $script:Results $LayoutInfo $ResolvedDataRoot $ResolvedOutputRoot 'FAILED (preflight)' $null ($( $preflightErrors -join "`n" ))
        throw "Preflight failed with $($preflightErrors.Count) error(s). No slices were extracted and no ZIP was created. See extraction_report.csv/.txt in: $ResolvedOutputRoot"
    }
    Write-Ok 'Preflight passed: all 984 slices fit inside their archives.'

    if ($PreflightOnly) {
        for ($i = 0; $i -lt $slices.Count; $i++) {
            $s = $slices[$i]
            $key = '{0}|{1}' -f [long]$s.ChunkDec, [long]$s.Archive
            $script:Results += New-ResultRow $s ($i + 1) 'PREFLIGHT_OK' 0 '' '' '' $archiveInfoByKey[$key].Path $archiveInfoByKey[$key].DirRel
        }
        $null = Write-Reports $script:Results $LayoutInfo $ResolvedDataRoot $ResolvedOutputRoot 'PREFLIGHT OK (nothing extracted)' $null $null
        Write-Ok 'Preflight-only mode finished. No slices were extracted.'
        exit 0
    }

    Write-Step 'Extracting 984 slices (read-only access to CAS files)...'
    New-Item -ItemType Directory -Path $slicesDir -Force | Out-Null
    $streams = @{}
    $failureText = $null
    try {
        for ($i = 0; $i -lt $slices.Count; $i++) {
            $s = $slices[$i]
            $index = $i + 1
            $key = '{0}|{1}' -f [long]$s.ChunkDec, [long]$s.Archive
            $archivePath = $archiveInfoByKey[$key].Path
            $dirRel = $archiveInfoByKey[$key].DirRel
            $outputName = Get-SliceOutputFileName $s $index
            $targetPath = Join-Path $slicesDir $outputName
            $outStream = $null
            try {
                if (-not $streams.ContainsKey($key)) {
                    $streams[$key] = [System.IO.File]::OpenRead($archivePath)
                }
                $inStream = $streams[$key]
                [void]$inStream.Seek([long]$s.Offset, [System.IO.SeekOrigin]::Begin)
                $outStream = [System.IO.File]::Create($targetPath)
                $buffer = New-Object -TypeName 'byte[]' -ArgumentList 1048576
                [long]$remaining = [long]$s.Size
                [long]$written = 0
                while ($remaining -gt 0) {
                    $toRead = [int][System.Math]::Min([long]$buffer.Length, $remaining)
                    $read = $inStream.Read($buffer, 0, $toRead)
                    if ($read -le 0) { throw "Unexpected end of archive while reading slice #$index at byte $($written) of $($s.Size)." }
                    $outStream.Write($buffer, 0, $read)
                    $written += $read
                    $remaining -= $read
                }
                $outStream.Dispose(); $outStream = $null
                $actualSize = (Get-Item -LiteralPath $targetPath).Length
                if ($actualSize -ne [long]$s.Size) {
                    throw "Size mismatch for slice #$index`: expected $($s.Size) bytes, actual $actualSize bytes."
                }
                $hash = (Get-FileHash -LiteralPath $targetPath -Algorithm SHA256).Hash
                $script:Results += New-ResultRow $s $index 'SUCCESS' $actualSize $hash '' $outputName $archivePath $dirRel
                Write-Host ("  [{0:D3}/984] OK  {1}" -f $index, $outputName)
            } catch {
                if ($null -ne $outStream) { try { $outStream.Dispose() } catch { } }
                if (Test-Path -LiteralPath $targetPath) { Remove-Item -LiteralPath $targetPath -Force -ErrorAction SilentlyContinue }
                $script:Results += New-ResultRow $s $index 'FAILED' 0 '' $_.Exception.Message $outputName $archivePath $dirRel
                $failureText = "Extraction stopped at slice #$index ($($s.Bundle)): $($_.Exception.Message) The partial file was deleted. No ZIP was created."
                break
            }
        }
    } finally {
        foreach ($k in @($streams.Keys)) {
            try { $streams[$k].Dispose() } catch { }
        }
    }

    if ($failureText) {
        $null = Write-Reports $script:Results $LayoutInfo $ResolvedDataRoot $ResolvedOutputRoot 'FAILED' $null $failureText
        throw $failureText
    }

    $zipPath = Join-Path $ResolvedOutputRoot 'FC27_Stage3_Manifests.zip'
    $ReportPaths = Write-Reports $script:Results $LayoutInfo $ResolvedDataRoot $ResolvedOutputRoot 'SUCCESS' $zipPath $null

    Write-Step 'Creating ZIP...'
    if (Test-Path -LiteralPath $zipPath) { Remove-Item -LiteralPath $zipPath -Force }
    try {
        Compress-Archive -LiteralPath @($slicesDir, $ReportPaths.Csv, $ReportPaths.Txt) -DestinationPath $zipPath -CompressionLevel Optimal -ErrorAction Stop
    } catch {
        if (Test-Path -LiteralPath $zipPath) { Remove-Item -LiteralPath $zipPath -Force -ErrorAction SilentlyContinue }
        $null = Write-Reports $script:Results $LayoutInfo $ResolvedDataRoot $ResolvedOutputRoot 'FAILED (zip)' $null $_.Exception.Message
        throw "ZIP creation failed; the incomplete ZIP was deleted. $($_.Exception.Message)"
    }
    try {
        Add-Type -AssemblyName System.IO.Compression.FileSystem -ErrorAction Stop
        $zip = [System.IO.Compression.ZipFile]::OpenRead($zipPath)
        try { $entryCount = $zip.Entries.Count } finally { $zip.Dispose() }
        if ($entryCount -lt 986) { throw "ZIP entry count is $entryCount, expected at least 986 (984 slices + 2 reports)." }
    } catch {
        Write-Warning "ZIP content verification was not completed: $($_.Exception.Message)"
    }

    Write-Host ''
    Write-Ok 'DONE: 984/984 slices extracted and verified.'
    Write-Host "Output folder : $ResolvedOutputRoot"
    Write-Host "Report (CSV)  : $($ReportPaths.Csv)"
    Write-Host "Report (TXT)  : $($ReportPaths.Txt)"
    Write-Host "ZIP           : $zipPath"
    Write-Host 'Upload only this ZIP (plus nothing else) to Dropbox. Do not upload the CAS archives.'
    exit 0
} catch {
    Write-FailLine $_.Exception.Message
    try {
        $errorLogDir = $ResolvedOutputRoot
        if (-not $errorLogDir -and $PSScriptRoot) { $errorLogDir = $PSScriptRoot }
        if (-not $errorLogDir) { $errorLogDir = (Get-Location).Path }
        $errorLogPath = Join-Path $errorLogDir 'FC27_extractor_error.txt'
        $errorText = "FC27 extractor v$($script:ExtractorVersion)`r`nDataRoot(param)=$DataRoot`r`nResolvedDataRoot=$ResolvedDataRoot`r`nOutputRoot=$ResolvedOutputRoot`r`nError:`r`n$($_.Exception.ToString())"
        [System.IO.File]::WriteAllText($errorLogPath, $errorText, [System.Text.Encoding]::UTF8)
        Write-Host "Error log: $errorLogPath (send this file if you need help)"
    } catch { }
    if ($ResolvedOutputRoot -and (Test-Path -LiteralPath $ResolvedOutputRoot)) {
        try {
            if ($script:Results.Count -eq 0 -and -not (Test-Path -LiteralPath (Join-Path $ResolvedOutputRoot 'extraction_report.csv'))) {
                $null = Write-Reports @() $LayoutInfo $ResolvedDataRoot $ResolvedOutputRoot 'FAILED' $null $_.Exception.Message
            }
        } catch { }
        Write-Host "Details: $ResolvedOutputRoot\extraction_report.csv and extraction_report.txt"
    }
    exit 1
}
