/*
 * Bounded libcanard (DroneCAN) transport harness with fault injection.
 * Compiled against the ArduPilot snapshot's modules/DroneCAN/libcanard (601ed35).
 * Two in-process instances; frames are passed through memory, no CAN bus.
 *
 *   cc -I<libcanard> org-libcanard-harness.c <libcanard>/canard.c -o harness
 *   ./harness > org-repos-evidence/dronecan/libcanard-harness.txt
 *
 * Each case prints the canardHandleRxFrame return codes and whether the
 * receiver's transfer callback fired with the original payload.
 */
#include <stdio.h>
#include <string.h>
#include <canard.h>

#define DTID 20000          /* arbitrary broadcast data type id */
#define SIG  0x0123456789ABCDEFULL
#define MAXF 64

static int rx_count;
static int rx_match;
static uint16_t rx_len;
static uint64_t accept_sig = SIG;
static uint8_t expected[120];
static uint16_t expected_len;

static bool should_accept(const CanardInstance* ins, uint64_t* sig, uint16_t id,
                          CanardTransferType type, uint8_t src)
{
    (void)ins; (void)type; (void)src;
    if (id != DTID) return false;
    *sig = accept_sig;
    return true;
}

static void on_rx(CanardInstance* ins, CanardRxTransfer* t)
{
    uint8_t buf[120];
    uint16_t i;
    (void)ins;
    rx_count++;
    rx_len = t->payload_len;
    for (i = 0; i < t->payload_len && i < sizeof(buf); i++)
        canardDecodeScalar(t, (uint32_t)i * 8U, 8, false, &buf[i]);
    rx_match = (t->payload_len == expected_len) && memcmp(buf, expected, expected_len) == 0;
}

static CanardCANFrame frames[MAXF];
static int nframes;

static void make_frames(uint16_t len, uint8_t* tid)
{
    static uint8_t tx_arena[4096];
    CanardInstance tx;
    uint16_t i;
    canardInit(&tx, tx_arena, sizeof(tx_arena), NULL, NULL, NULL);
    canardSetLocalNodeID(&tx, 10);
    for (i = 0; i < len; i++) expected[i] = (uint8_t)(i * 7 + 3);
    expected_len = len;
    canardBroadcast(&tx, SIG, DTID, tid, CANARD_TRANSFER_PRIORITY_MEDIUM, expected, len);
    nframes = 0;
    for (CanardCANFrame* f; (f = canardPeekTxQueue(&tx)) != NULL && nframes < MAXF; canardPopTxQueue(&tx))
        frames[nframes++] = *f;
}

static void run(const char* name, const CanardCANFrame* fs, int n)
{
    static uint8_t rx_arena[4096];
    CanardInstance rx;
    int i;
    canardInit(&rx, rx_arena, sizeof(rx_arena), on_rx, should_accept, NULL);
    canardSetLocalNodeID(&rx, 20);
    rx_count = 0; rx_match = 0; rx_len = 0;
    printf("%-34s frames=%2d rc=[", name, n);
    for (i = 0; i < n; i++)
        printf("%s%d", i ? "," : "", canardHandleRxFrame(&rx, &fs[i], 1000U + (uint64_t)i * 100U));
    printf("] callbacks=%d payload_len=%u payload_match=%d\n", rx_count, rx_len, rx_match);
}

int main(void)
{
    CanardCANFrame f[MAXF];
    uint8_t tid = 0;
    int n, i;

    printf("libcanard harness; error codes: BAD_CRC=%d WRONG_TOGGLE=%d MISSED_START=%d SHORT_FRAME=%d "
           "UNEXPECTED_TID=%d NOT_WANTED=%d INCOMPATIBLE=%d\n",
           -CANARD_ERROR_RX_BAD_CRC, -CANARD_ERROR_RX_WRONG_TOGGLE, -CANARD_ERROR_RX_MISSED_START,
           -CANARD_ERROR_RX_SHORT_FRAME, -CANARD_ERROR_RX_UNEXPECTED_TID, -CANARD_ERROR_RX_NOT_WANTED,
           -CANARD_ERROR_RX_INCOMPATIBLE_PACKET);

    make_frames(5, &tid);
    run("single_frame_ok", frames, nframes);

    make_frames(40, &tid);
    n = nframes;
    run("multi_frame_ok", frames, n);

    memcpy(f, frames, sizeof(frames));
    f[2].data[1] ^= 0x01;                       /* payload bit flip in a middle frame */
    run("multi_payload_bitflip", f, n);

    memcpy(f, frames, sizeof(frames));
    f[0].data[0] ^= 0x01;                       /* corrupt transfer CRC (first two bytes) */
    run("multi_crc_byte_flip", f, n);

    memcpy(f, frames, sizeof(frames));
    for (i = 2; i < n - 1; i++) f[i] = frames[i + 1];  /* drop a middle frame */
    run("multi_drop_middle", f, n - 1);

    memcpy(f, frames, sizeof(frames));
    for (i = n; i > 2; i--) f[i] = f[i - 1];  /* duplicate a middle frame */
    run("multi_duplicate_middle", f, n + 1);

    run("multi_missing_start", frames + 1, n - 1);

    memcpy(f, frames, sizeof(frames));
    f[n - 1].data[f[n - 1].data_len - 1] ^= 0x20; /* flip toggle bit of the tail byte */
    run("multi_tail_toggle_flip", f, n);

    memcpy(f, frames, sizeof(frames));
    f[0].data_len = 0;                          /* truncated frame (no tail byte) */
    run("zero_length_frame", f, 1);

    accept_sig = SIG ^ 1ULL;                    /* receiver uses the wrong data type signature */
    run("multi_wrong_signature", frames, n);
    make_frames(5, &tid);
    run("single_wrong_signature", frames, nframes);
    accept_sig = SIG;

    memcpy(f, frames, sizeof(frames));
    f[0].id &= ~CANARD_CAN_FRAME_EFF;           /* standard (11-bit) frame */
    run("non_extended_id", f, 1);

    memcpy(f, frames, sizeof(frames));
    f[0].id = (f[0].id & ~(0xFFFFUL << 8)) | (12345UL << 8); /* other data type id */
    run("unwanted_data_type", f, 1);

    make_frames(40, &tid);
    memcpy(f, frames, sizeof(frames));
    memcpy(f + nframes, frames, sizeof(CanardCANFrame) * (size_t)nframes); /* whole transfer replayed */
    run("multi_replayed_twice", f, nframes * 2);
    return 0;
}
