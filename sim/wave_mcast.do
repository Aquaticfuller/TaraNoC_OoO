# Waves of the merge units of group 0 (QuestaSim, `make -f domain.mk gui`).
# One clock cycle is 2 ns. Everything below group 0's merge logic and tile 0 is recorded, so further
# signals of these can be added after the run; the rest of the design is not recorded.
#
# The two arrays to look at first:
#   wide slice v     entry_q   one element per entry: state (IDLE, HOLD, FLIGHT, CAST), sharers so far, hold
#                              counter, key (address of the line). Needs a build without TARGET_SYNTHESIS.
#   narrow tile 0    mshr_q    the entry array of the original MergeCast core (state IDLE, WAIT_RESP,
#                              DRAIN_RESP, CACHED, RESP_HOLD), with mshr_q_valid; pool_q is its overflow entry.
onerror {resume}
set G {/mempool_tb/dut/i_mempool_cluster/gen_groups_x[0]/gen_groups_y[0]/gen_rtl_group/i_group/i_mempool_group}
set W $G/gen_mcast_wide/i_mshr_group_wide
set N $G/gen_mcast_narrow[0]/gen_on/i_mshr_tile_narrow

log -r $W/*
log -r $N/*
log -r $G/gen_tiles[0]/i_tile/*

add wave -group clk /mempool_tb/clk /mempool_tb/rst_n
# The group's configuration (written by the kernel through the tile's register window, 0xC0 + 4 * index),
# the per-tile enables ([3:0] words of Spatz unit v merge, [7:4] lines merge) and busy bits.
add wave -group config -radix hex $G/mshr_cfg $G/mshr_wr_valid $G/mshr_wr_idx $G/mshr_wr_data $G/mcast_stat

foreach v {0 1} {
  set S $W/gen_slice[$v]/i_slice
  add wave -group "wide slice $v" -radix hex $S/entry_q
  add wave -group "wide slice $v" -group requests  $S/req_valid_i $S/req_ready_o $S/req_bank_i -radix hex $S/req_key_i
  add wave -group "wide slice $v" -group entries   $S/valid_q $S/closed_q $S/issued_q -radix unsigned $S/cnt_q $S/hold_q -radix hex $S/key_q
  add wave -group "wide slice $v" -group fetch     $S/fetch_valid_o $S/fetch_ready_i -radix hex $S/fetch_key_o $S/fetch_tag_o
  add wave -group "wide slice $v" -group response  $S/resp_valid_i $S/resp_ready_o -radix hex $S/resp_tag_i
  add wave -group "wide slice $v" -group cast      $S/dv_q $S/cur_q $S/pend_q $S/dlv_valid_o $S/dlv_ready_i $S/busy_o
}
add wave -group "wide ports" $W/en_i $W/tile_req_valid_i $W/tile_req_ready_o $W/merge \
  $W/noc_req_valid_o $W/noc_req_ready_i $W/noc_resp_valid_i $W/tile_resp_valid_o $W/tile_resp_ready_i

set C $N/i_core
add wave -group "narrow tile 0" -radix hex $C/mshr_q_valid $C/mshr_q $C/pool_q_valid $C/pool_q
add wave -group "narrow tile 0" -group requests  $N/en_i $N/tile_req_valid_i $N/tile_req_ready_o
add wave -group "narrow tile 0" -group fetch     $N/noc_req_valid_o $N/noc_req_ready_i
add wave -group "narrow tile 0" -group response  $N/noc_resp_valid_i $N/noc_resp_ready_o $N/tile_resp_valid_o $N/tile_resp_ready_i
add wave -group "narrow tile 0" -group core      $N/c_req_in_valid $N/c_req_in_ready $N/c_req_out_valid $N/c_req_out_ready \
  $N/c_resp_in_valid $N/c_resp_in_ready $N/c_resp_out_valid $N/c_resp_out_ready $C/mshr_busy_o
configure wave -signalnamewidth 1
