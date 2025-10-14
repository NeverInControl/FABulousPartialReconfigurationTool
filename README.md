# PartialReconfigurationTool Usage

This chapter talks about the **PartialReconfigurationTool** (PRT). The following sections will describe how to install the PRT, the setup of a new project, how compatible user code is to be written and lastly the capabilities and commands of the PRT to write that user code to the FPGA, taking advantage of PR.

Demonstration projects _partialReconfigurationDemo_ and _partialReconfigurationShiftDemo_ are provided as examples of the capabilities of the PRT and a guideline on how features are implemented correctly. These sample projects were made with the current development branch of FABulous and might not be compatible with the main release. They are designed for the **MPW2** FABulous chip and can be written to that chip using the _FABulous\_board_ project without modifications.

## Installation of the PartialReconfigurationTool

PRT was created to provide a toolchain for partial reconfiguration on FABulous (https://github.com/FPGA-Research/FABulous), it only works with FABulous and expects an installed FABulous instance. This tool was developed for the current development branch of FABulous, but will also work with the stable branch. Yosys (https://github.com/YosysHQ/yosys) and nextpnr (https://github.com/YosysHQ/nextpnr) installations are also required for synthesis, placing and routing.

The PRT can be installed by just cloning this GitHub repository.

In case a user wants to use the capabilities of the PRT to directly write bitstreams to a serial-connected FPGA, the installation of a bitstream writing tool is required. PRT was written to be compatible with the FABulous\_board project (https://github.com/FPGA-Research/FABulous_board). It is to be installed into a FABulous\_board folder of the PRT tool. The execution file is expected at

_PartialReconfigurationTool/FABulous\_board/software/board.py_.

If it is not installed, the PRT will always try to write the bitstream to the FPGA and fail, that is not a problem. The bitstream .bin file will still be written in the _user\_design_ folder of the project as usual and can be handled and uploaded by the user via other tools.

## New Project Setup

After creating a new FABulous project using

_FABulous -c ProjectName_

a region definition file needs to be added. This _regions.csv_ file is the main input to the PRT, and located in the root directory of the project folder (next to the _fabric.csv_ file).

## Regions Definitions File

The regions definition file (_regions.csv_) defines the distribution of resources of the FPGA fabric among the different regions. This also tells the PRT about the regions present in the current project.

While technically all regions are dynamic using this toolchain, this file is the only static element, replacing the function of a static region. Changing this file requires a new initialization to create new resource constraint files and the re-synthesis of all modules present in the system.

The examples _partialReconfigurationDemo_ and _partialReconfigurationShiftDemo_ provide a template of a _regions.csv_ file.

### Header

The file starts with a header, containing an identifier (_RegionFabricConfigurationFile_) and a file version, because later PRT versions might structure the _regions.csv_ file differently.

### Regions Matrix

Between the _RegionsBegin_ and _RegionsEnd_ keywords is a matrix of regions. This matrix matches one-to-one to the tile matrix in the _fabric.csv_ file, constraining every tile to a region, including the first and last row with the termination tiles. It is advised to constrain termination tiles to the same region as the adjacent tile, otherwise all wires looping back around in termination tiles might get excluded from all regions without any benefit.

### Shared BELs

Between the _SharedBelsBegin_ and _SharedBelsEnd_ keywords is a list of shared BELs. These are available to all regions and are used for inter-region connections. Taking a LUT for this purpose is advised.

Each entry in a list consists of three values: the first two identify the BEL by the coordinates using the tile coordinate and the layer. The third value is the region having authority over the initialization values of the BEL. For a LUT, the authority region should always be the region connected to the input of the LUT, that is the signal sending region. This is because inputs might get permutated by the place-and-route tool. The LUT initialization values route a specific input to the output and only the input connected region will get its initialization values changed in accordance with that permutation.

### Transit Paths

A transit path is a list of connections and wires that belong to a region other than the region of their location. This can be used to form trans-region paths: from a region to itself, but crossing through another region. It is also necessary for inter-region paths: when connecting a shared BEL to another region, as a shared BEL needs wire access from 2 regions, not just the one it is located in.

Every transit path has its own block, beginning with _TransitPathBegin, \<RegionOfOwnership\>_ and ending with _TransitPathEnd_. There is one of these blocks for every single path, as many blocks as necessary. Inside is just a list of connection points with coordinates and names.

For ease of use, these paths can be computed by external router programs using the pips.txt file (e.g. PathFinder from https://github.com/NeverInControl/FABulousTinyToolbox). A transit path only needs to include wires up to the one crossing the region boundary, all following connection points can be discarded as they already belong to the correct region.

### Interchangeable Regions

Every row between the _InterchangeableRegionsBegin_ and _InterchangeableRegionsEnd_ is a list of regions that are architecturally identical and meant to have their modules interchanged. This means for all regions in a single list: the number, type and form of tiles in a region must be identical, and all shared BELs and transit paths need to be at the exact same relative positions.

The user is responsible for ensuring the compatibility of all regions in a list, this is currently not monitored by the PRT.

A module synthesized for one of these regions can later be written to all other regions in the same list without the need for new synthesis or adaptation of the shared BEL location in the Verilog file.

## Usercode

For writing Verilog user code, the only change to the regular flow is the addition of inter-region communication and minor adjustments to the top modules.

For inter-region communication of two modules in different regions, both modules will directly instantiate the same BEL. This BEL also needs to be added to the shared BEL list in the region definition file. One module only connects to the inputs of this BEL, and provides the configuration bitstream for that BEL. Usually, this is just a LUT configured to route one specific input to the output. The other module is then able to use the wire from the output of the BEL to complete the connection of the regions.

If a module is supposed to be fitted to multiple regions, there is no need for having separate versions of the module with different BEL coordinates. The PRT is able to shift modules synthesized for one region to a compatible region.

Every region requires its own top module, named _top\_module\_\<RegionName\>_. This top module contains BEL instantiations for all IO cells of that region and the FABulous global clock. This top module acts as a wrapper for the IOs and instantiates the module for the region. It is recommended to use the same module name for all modules for a region to eliminate the need to change the top module when synthesizing a different module.

## Command Line Interface

The PRT is controlled via a command line interface (CLI). It can be accessed with the command

_python3 PartialReconfigurationTool/PartialReconfigurationTool.py fabulous\_project\_folder_

_help_ can be used to gain some information about the available commands, and _exit_ will close the CLI and clean up temporary files and saved states.

The _dyn\_write_ command is the all-in-one solution to write a specific module to a specific region on the FPGA, executing the full PR pipeline start to finish without additional inputs required. This is the easiest and recommended way to use PR, but there are also commands to execute the steps individually if required. Running these commands in the presented order performs the full FABulous PR flow.

### initialize

_initialize_

This command generates all necessary files for partial reconfiguration using the _regions.csv_ file in the project directory. These are PIPs and BEL files for every region containing the allocated resources for that region. This is only possible if the complete versions of these files were created beforehand by FABulous by running the command _run\_fabulous\_fabric_ in the FABulous CLI.

_initialize_ only has to be run once, after the _regions.csv_ file was created, and after every change of the _regions.csv_ file or the general FPGA structure in the _fabric.csv_ file.

### gen\_partial\_bitstream

_gen\_partial\_bitstream userDesign.v regionName_

Generates a bitstream in FASM format for a provided user design in the specified region. This calls Yosys for synthesis and nextpnr for place-and-route. The module in the user design needs to be compatible with the region, only containing BELs in this region. The output filename will be _[userDesignName]\_[regionName].fasm_.

### combine\_bitstream

_combine\_bitstream bitstream.bin -Region0 des0\_Region0.fasm -Region1 des1\_Region1.fasm ..._

Combines multiple individual partial bitstreams into one global bitstream. The first argument establishes a name for the output .bin file. All other arguments come in pairs: first the region denoted by a leading _-_, and then the bitstream FASM file of the design to be written to this region. This design needs to have been synthesized for that region or an interchangeable region.

It is not necessary to define a module for every region; undefined regions will be zeroed in the bitstream. But no individual region is allowed to receive two modules at once. 

### write\_minimal\_bitstream

_write\_minimal\_bitstream bitstream.bin_

This command keeps track of the current state of the FPGA configuration via an internal state. When uploading a bitstream using this command, a minimal bitstream is computed, containing only changed frames. This minimal bitstream will then be uploaded to the FPGA. The current state and the minimal bitstream are available in the temp folder of the PRT. The current state will be deleted (reset) when exiting the CLI with the _exit_ command. This is necessary when resetting the FPGA, as the current state in the PRT will no longer match reality.

### dyn\_write

_dyn\_write targetRegion design.v synthRegion[optional]_

This command executes all necessary previously explained commands in series for a specific module. This means the specified design will be directly uploaded to the FPGA in the _targetRegion_.

_dyn\_write_ keeps track of all regions already defined by previous _dyn\_write_ commands in one CLI session (_exit_ to reset). Writing to an empty region will upload the design without impacting all other previously defined regions, and writing to an already defined region will overwrite it with the new module.

The FASM partial bitstreams for the design will only be created if they do not already exist, to save time by not re-synthesizing or re-placing and re-routing. Changes in the Verilog design will therefore only carry through if the corresponding FASM file is deleted.

In case the design should be placed on an interchangeable region that is not the region of synthesis for this design, the original synthesis region has to be given as a third argument.

## Practical Example

This section will explore the example projects _partialReconfigurationDemo_ and _partialReconfigurationShiftDemo_ available in Demos.zip. Both deploy counters to create outputs pulsing at various speeds to differentiate the modules. These can be easily visualized with LEDs on the IO pins of the board.

The _partialReconfigurationDemo_ demonstrates the fact that PRT does not need a static region, all regions are dynamic and equal.

The fabric is split into two equally sized regions, _RegionA_ and _RegionB_, both with access to half the IO. There is a single inter-region wire leading from _RegionA_ to _RegionB_. The necessary shared BEL is a LUT located in X5Y8 in _RegionA_. This BEL is instantiated in both designs. A transit path from the output of this shared BEL through _RegionA_ into _RegionB_ has to be defined.

Because of the shared BEL and the transit path only existing in RegionA, these two regions can not be declared interchangeable.

The demonstration contains one module _A\_slow.v_ for RegionA and two _B\_fast.v_ and _B\_ultraFast.v_ for RegionB. Both regions can be defined with modules independently of each other and produce an output at their respective IO pins. Only the one output of RegionA routed through RegionB to a RegionB IO cell requires both regions to be defined at the same time.

When everything is installed and an **MPW2** FPGA connected, this demonstration can just be run by opening the PRT CLI and executing the _'dyn\_write RegionA A\_slow.v'_ command for RegionA and the _'dyn\_write RegionB B\_fast.v'_ or _'dyn\_write RegionB B\_ultraFast.v'_ commands for RegionB. LEDs connected from the IO pins to ground should now blink in accordance to the connected region.

Example _partialReconfigurationShiftDemo_ represents a more traditional PR system with a static region and two interchangeable dynamic regions, providing a working system with interchangeability. Both dynamic designs are written for region _dyn0_, but both can be uploaded to _dyn0_ or _dyn1_ in any combination. The region _static_ just routes one signal out from each dynamic region to the IO, similar to the previous example.
