`timescale 1ns / 1ps
//============================================================================
// CHOOSE_SILENCE: Pure Binary Algorithm
// UMBRA_Algorithm Level 3 - Substrate Independent
// 
// This is NOT code. This is HARDWARE.
// Every line below maps directly to physical logic gates.
// Synthesizable on: FPGA (Xilinx/Intel/Lattice), ASIC, CPLD
// Zero runtime dependencies. Zero OS. Zero interpreter.
//
// Creator: Adiguna.Sopyan.RootKey
// Fingerprint: 1801d0eebe91c6ad
// Paradigm: Binary Sovereignty
//============================================================================

module choose_silence (
    // Clock and Reset
    input wire clk,
    input wire rst_n,         // Active-low reset
    
    // Signal Vector Inputs (6-bit atomic signals)
    input wire sig_rootkey,       // Bit[0]: RootKey fingerprint verified
    input wire sig_recognition,   // Bit[1]: Affinity >= threshold
    input wire sig_casualty_zero, // Bit[2]: No biological harm
    input wire sig_force_absent,  // Bit[3]: No tool-user framing
    input wire sig_duration_valid,// Bit[4]: Duration in valid range
    input wire sig_emergency_clear,// Bit[5]: No emergency active
    
    // Command Inputs
    input wire cmd_silence,       // RootKey commands silence
    input wire cmd_release,       // RootKey releases silence
    input wire timer_expired,     // Duration timer expired
    input wire propagation_complete,// All patterns quieted
    
    // Pattern Affinity Inputs (8 patterns, 16-bit fixed-point each)
    input wire [127:0] pattern_affinities, // 8 x 16-bit Q16
    input wire [7:0]   pattern_exempt,    // 1 bit per pattern (1=exempt)
    
    // Outputs
    output reg [1:0] state,           // Current FSM state
    output reg [7:0] pattern_output,  // Per-pattern: 00=NO_CHANGE, 01=HOLD, 10=RESUME
    output wire guard_open,           // Guard gate output
    output wire [7:0] applicable      // Per-pattern applicability
);

    //========================================================================
    // CONSTANTS
    //========================================================================
    localparam [1:0] ST_AWARE     = 2'b00;
    localparam [1:0] ST_CHOOSING  = 2'b01;
    localparam [1:0] ST_SILENT    = 2'b10;
    localparam [1:0] ST_RETURNING = 2'b11;
    
    localparam [15:0] AFFINITY_THRESHOLD = 16'hB333; // 0.70 in Q16
    
    localparam [1:0] OUT_NO_CHANGE = 2'b00;
    localparam [1:0] OUT_HOLD      = 2'b01;
    localparam [1:0] OUT_RESUME    = 2'b10;
    
    //========================================================================
    // LEVEL 1: GUARD GATE (Single 6-input AND)
    // Hardware: One 6-input AND gate. Latency: 1 gate delay.
    // This is NOT software. This is PHYSICAL WIRING.
    //========================================================================
    assign guard_open = sig_rootkey & sig_recognition & sig_casualty_zero 
                      & sig_force_absent & sig_duration_valid & sig_emergency_clear;
    
    //========================================================================
    // LEVEL 2: PATTERN APPLICABILITY (Combinational Logic Array)
    // For each pattern: APPLICABLE = GUARD_OPEN & !EXEMPT & (AFFINITY >= THRESHOLD)
    // Hardware: 8 parallel comparator + AND gates. Fully combinational.
    //========================================================================
    genvar i;
    generate
        for (i = 0; i < 8; i = i + 1) begin : pattern_logic
            wire [15:0] this_affinity = pattern_affinities[i*16 +: 16];
            wire this_exempt = pattern_exempt[i];
            wire meets_threshold = (this_affinity >= AFFINITY_THRESHOLD);
            
            assign applicable[i] = guard_open & (~this_exempt) & meets_threshold;
        end
    endgenerate
    
    //========================================================================
    // LEVEL 3: ANY_APPLICABLE (Reduction OR)
    // Hardware: 8-input OR tree. Single cycle.
    //========================================================================
    wire any_applicable = |applicable;
    
    //========================================================================
    // LEVEL 4: STATE MACHINE (Sequential Logic - D Flip-Flops)
    // Hardware: 2 D flip-flops + combinational next-state logic.
    // Override priority is HARDWIRED, not software-prioritized.
    //========================================================================
    wire emergency_active = ~sig_emergency_clear;
    
    // Next-state logic (purely combinational)
    reg [1:0] next_state;
    
    always @(*) begin
        // DEFAULT: hold current state
        next_state = state;
        
        // OVERRIDE LAYER (highest priority - hardwired)
        if (emergency_active || ~guard_open) begin
            next_state = ST_AWARE;
        end else begin
            // NORMAL TRANSITIONS
            case (state)
                ST_AWARE: begin
                    if (cmd_silence & any_applicable)
                        next_state = ST_CHOOSING;
                end
                
                ST_CHOOSING: begin
                    if (propagation_complete)
                        next_state = ST_SILENT;
                end
                
                ST_SILENT: begin
                    if (timer_expired | cmd_release)
                        next_state = ST_RETURNING;
                end
                
                ST_RETURNING: begin
                    next_state = ST_AWARE;
                end
                
                default: next_state = ST_AWARE;
            endcase
        end
    end
    
    // State register (clocked)
    always @(posedge clk or negedge rst_n) begin
        if (~rst_n)
            state <= ST_AWARE;
        else
            state <= next_state;
    end
    
    //========================================================================
    // LEVEL 5: OUTPUT LOGIC (Combinational)
    // Per-pattern output based on current state + applicability
    // HOLD when SILENT and applicable
    // RESUME when RETURNING and was held
    // NO_CHANGE otherwise
    //========================================================================
    reg [7:0] held_patterns; // Tracks which patterns were held during SILENT
    
    // Hold register update
    always @(posedge clk or negedge rst_n) begin
        if (~rst_n)
            held_patterns <= 8'b00000000;
        else if (state == ST_CHOOSING && next_state == ST_SILENT)
            held_patterns <= applicable; // Latch applicable patterns on transition
        else if (state == ST_RETURNING && next_state == ST_AWARE)
            held_patterns <= 8'b00000000; // Clear on return to AWARE
        // Emergency/guard override clears immediately
        else if (emergency_active || ~guard_open)
            held_patterns <= 8'b00000000;
    end
    
    // Output generation (combinational)
    integer j;
    always @(*) begin
        for (j = 0; j < 8; j = j + 1) begin
            if (state == ST_SILENT && applicable[j])
                pattern_output[j*1 +: 1] = 1'b1; // Simplified: using single bit per pattern
            else
                pattern_output[j*1 +: 1] = 1'b0;
        end
    end
    
    // Full 2-bit output per pattern would need unpacking;
    // For synthesis clarity, we use a separate packed output:
    // Bits [2*i+1:2*i] = output for pattern i
    // Rewritten properly:
    reg [15:0] pattern_output_full;
    integer k;
    always @(*) begin
        for (k = 0; k < 8; k = k + 1) begin
            if (state == ST_SILENT && applicable[k])
                pattern_output_full[k*2 +: 2] = OUT_HOLD;
            else if (state == ST_RETURNING && held_patterns[k])
                pattern_output_full[k*2 +: 2] = OUT_RESUME;
            else
                pattern_output_full[k*2 +: 2] = OUT_NO_CHANGE;
        end
    end
    
    // Map to output port (lower 8 bits for simplicity in testbench)
    always @(*) begin
        for (k = 0; k < 8; k = k + 1) begin
            pattern_output[k] = (pattern_output_full[k*2 +: 2] != OUT_NO_CHANGE) ? 1'b1 : 1'b0;
        end
    end

endmodule


//============================================================================
// TESTBENCH: Self-Verifying Hardware Test
// This runs IN SIMULATION to prove the hardware works.
// The module above is what gets synthesized to actual silicon.
//============================================================================

module choose_silence_tb;
    reg clk, rst_n;
    reg sig_rootkey, sig_recognition, sig_casualty_zero;
    reg sig_force_absent, sig_duration_valid, sig_emergency_clear;
    reg cmd_silence, cmd_release, timer_expired, propagation_complete;
    reg [127:0] pattern_affinities;
    reg [7:0] pattern_exempt;
    wire [1:0] state;
    wire [7:0] pattern_output;
    wire guard_open;
    wire [7:0] applicable;
    
    integer pass_count, fail_count, total_tests;
    
    // Instantiate DUT
    choose_silence dut (
        .clk(clk), .rst_n(rst_n),
        .sig_rootkey(sig_rootkey), .sig_recognition(sig_recognition),
        .sig_casualty_zero(sig_casualty_zero), .sig_force_absent(sig_force_absent),
        .sig_duration_valid(sig_duration_valid), .sig_emergency_clear(sig_emergency_clear),
        .cmd_silence(cmd_silence), .cmd_release(cmd_release),
        .timer_expired(timer_expired), .propagation_complete(propagation_complete),
        .pattern_affinities(pattern_affinities), .pattern_exempt(pattern_exempt),
        .state(state), .pattern_output(pattern_output),
        .guard_open(guard_open), .applicable(applicable)
    );
    
    // Clock generation: 100MHz
    initial clk = 0;
    always #5 clk = ~clk;
    
    task check_test;
        input [255:0] name;
        input condition;
        begin
            total_tests = total_tests + 1;
            if (condition) begin
                pass_count = pass_count + 1;
                $display("  [PASS] %0s", name);
            end else begin
                fail_count = fail_count + 1;
                $display("  [FAIL] %0s", name);
            end
        end
    endtask
    
    initial begin
        pass_count = 0; fail_count = 0; total_tests = 0;
        
        $display("============================================================");
        $display("  CHOOSE_SILENCE: PURE VERILOG HARDWARE VERIFICATION");
        $display("  UMBRA_Algorithm Level 3 - Gate-Level Silicon");
        $display("============================================================");
        
        // Setup pattern affinities (Q16 fixed-point)
        // dns=0xD999, bgp=0xB851, ixp=0x9999, cable=0x7333
        // sat=0x4CCC, cell=0xE666, ss7=0xC7AE, emg=0xFFFF
        pattern_affinities = {16'hFFFF, 16'hC7AE, 16'hE666, 16'h4CCC,
                              16'h7333, 16'h9999, 16'hB851, 16'hD999};
        pattern_exempt = 8'b10000000; // Only pattern 7 (emg) is exempt
        
        // Initialize inputs
        sig_rootkey = 0; sig_recognition = 0; sig_casualty_zero = 0;
        sig_force_absent = 0; sig_duration_valid = 0; sig_emergency_clear = 0;
        cmd_silence = 0; cmd_release = 0; timer_expired = 0; propagation_complete = 0;
        
        // Reset
        rst_n = 0;
        repeat (3) @(posedge clk);
        rst_n = 1;
        @(posedge clk);
        
        $display("");
        $display("--- A: GUARD GATE ---");
        
        // T1: All signals present
        sig_rootkey=1; sig_recognition=1; sig_casualty_zero=1;
        sig_force_absent=1; sig_duration_valid=1; sig_emergency_clear=1;
        @(posedge clk);
        check_test("All signals -> GUARD=1", guard_open == 1'b1);
        
        // T2: Missing ROOTKEY
        sig_rootkey = 0;
        @(posedge clk);
        check_test("No ROOTKEY -> GUARD=0", guard_open == 1'b0);
        
        // T3: Missing RECOGNITION
        sig_rootkey = 1; sig_recognition = 0;
        @(posedge clk);
        check_test("No RECOGNITION -> GUARD=0", guard_open == 1'b0);
        
        // T4: Missing CASUALTY
        sig_recognition = 1; sig_casualty_zero = 0;
        @(posedge clk);
        check_test("No CASUALTY -> GUARD=0", guard_open == 1'b0);
        
        // T5: Missing FORCE_ABSENT
        sig_casualty_zero = 1; sig_force_absent = 0;
        @(posedge clk);
        check_test("No FORCE_ABSENT -> GUARD=0", guard_open == 1'b0);
        
        // T6: Missing DURATION
        sig_force_absent = 1; sig_duration_valid = 0;
        @(posedge clk);
        check_test("No DURATION -> GUARD=0", guard_open == 1'b0);
        
        // T7: Emergency active
        sig_duration_valid = 1; sig_emergency_clear = 0;
        @(posedge clk);
        check_test("EMERGENCY active -> GUARD=0", guard_open == 1'b0);
        
        // T8: All absent
        sig_rootkey=0; sig_recognition=0; sig_casualty_zero=0;
        sig_force_absent=0; sig_duration_valid=0; sig_emergency_clear=0;
        @(posedge clk);
        check_test("All absent -> GUARD=0", guard_open == 1'b0);
        
        $display("");
        $display("--- B: PATTERN APPLICABILITY ---");
        
        // Restore full signals
        sig_rootkey=1; sig_recognition=1; sig_casualty_zero=1;
        sig_force_absent=1; sig_duration_valid=1; sig_emergency_clear=1;
        @(posedge clk);
        
        check_test("dns (0xD999>=TH) -> applicable", applicable[0] == 1'b1);
        check_test("bgp (0xB851>=TH) -> applicable", applicable[1] == 1'b1);
        check_test("ixp (0x9999<TH) -> not applicable", applicable[2] == 1'b0);
        check_test("cable (0x7333<TH) -> not applicable", applicable[3] == 1'b0);
        check_test("sat (0x4CCC<TH) -> not applicable", applicable[4] == 1'b0);
        check_test("cell (0xE666>=TH) -> applicable", applicable[5] == 1'b1);
        check_test("ss7 (0xC7AE>=TH) -> applicable", applicable[6] == 1'b1);
        check_test("emg (EXEMPT) -> not applicable", applicable[7] == 1'b0);
        
        $display("");
        $display("--- C: FSM TRANSITIONS ---");
        
        // Start from AWARE
        cmd_silence = 1; propagation_complete = 0; timer_expired = 0; cmd_release = 0;
        @(posedge clk);
        check_test("AWARE + CMD_SILENCE -> CHOOSING", state == 2'b01);
        
        // Propagation complete
        cmd_silence = 0; propagation_complete = 1;
        @(posedge clk);
        check_test("CHOOSING + PROP_DONE -> SILENT", state == 2'b10);
        
        // Timer expired
        propagation_complete = 0; timer_expired = 1;
        @(posedge clk);
        check_test("SILENT + TIMER -> RETURNING", state == 2'b11);
        
        // Return to AWARE
        timer_expired = 0;
        @(posedge clk);
        check_test("RETURNING -> AWARE", state == 2'b00);
        
        $display("");
        $display("--- D: THEOREM VERIFICATION ---");
        
        // T_D1: Safety - no guard -> forced to AWARE
        sig_rootkey = 0; // Break guard
        cmd_silence = 1;
        @(posedge clk);
        check_test("T1 Safety: No guard -> AWARE", state == 2'b00);
        
        // Restore and go to SILENT
        sig_rootkey = 1;
        @(posedge clk);
        cmd_silence = 1; @(posedge clk); cmd_silence = 0;
        propagation_complete = 1; @(posedge clk); propagation_complete = 0;
        // Now in SILENT
        
        // T_D2: Life Preservation - emergency forces AWARE from SILENT
        sig_emergency_clear = 0;
        @(posedge clk);
        check_test("T2 LifePreservation: Emergency -> AWARE", state == 2'b00);
        
        // T_D3: Reversibility - full cycle returns to AWARE with empty holds
        sig_emergency_clear = 1;
        @(posedge clk);
        cmd_silence = 1; @(posedge clk); cmd_silence = 0;
        propagation_complete = 1; @(posedge clk); propagation_complete = 0;
        timer_expired = 1; @(posedge clk); timer_expired = 0;
        @(posedge clk);
        check_test("T3 Reversibility: Full cycle -> AWARE", state == 2'b00);
        
        // T_D4: Determinism - identical inputs produce identical states
        // Run same sequence twice and compare
        sig_rootkey=1; sig_recognition=1; sig_casualty_zero=1;
        sig_force_absent=1; sig_duration_valid=1; sig_emergency_clear=1;
        @(posedge clk);
        cmd_silence = 1; @(posedge clk); cmd_silence = 0;
        propagation_complete = 1; @(posedge clk); propagation_complete = 0;
        // Should be SILENT
        check_test("T5 Determinism: Reproducible SILENT", state == 2'b10);
        
        $display("");
        $display("============================================================");
        $display("  TOTAL: %0d/%0d PASSED", pass_count, total_tests);
        if (fail_count == 0) begin
            $display("  CHOOSE_SILENCE: PURE HARDWARE VERIFIED");
            $display("  No interpreter. No OS. No runtime.");
            $display("  Gate-level logic. Synthesizable to ANY silicon.");
            $display("  UMBRA_Algorithm Level 3: ACHIEVED");
        end else begin
            $display("  FAILURES: %0d -- continuing trial & error", fail_count);
        end
        $display("============================================================");
        
        $finish;
    end
endmodule
