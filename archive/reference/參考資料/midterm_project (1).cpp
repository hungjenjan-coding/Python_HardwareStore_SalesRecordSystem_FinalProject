#include <vector>
#include <algorithm>
#include <chrono>
using namespace std;

// =====================================================================
// 函式關係（簡略）：
// HillClimbSolve
//   ├─ generateInitialState（貪婪建構起點，內部靠 unitProfit/betterCandidate 估算，不呼叫 BestAllocation）
//   ├─ evaluateState（唯一會呼叫 BestAllocation 的地方）
//   │    ├─ collectOpenIds（開關陣列 → 索引清單）
//   │    ├─ BestAllocation（內層，拿 grossMargin）
//   │    └─ fixedCost（扣 h_j、f_i，算出 netProfit）
//   └─ 爬山迴圈：canFlip/flip 翻開關 → evaluateState 評分 → 比較後接受或還原
// TimeBudget / canEvaluate / canKeepConstructing：各階段共用的時間安全檢查
// =====================================================================

// 一個候選倉庫地點
struct Warehouse {
    int id;
    int ux, uy;          // 座標 (u_j, v_j)
    long long h;          // 平均每日設置成本 h_j
    long long K;          // 容量 K_j
    bool isExcluded;      // Phase 0 過濾後標記：true 代表這個倉庫永遠不開
};

// 一個候選零售店區域
struct Store {
    int id;
    int sx, sy;           // 座標 (x_i, y_i)
    long long D;           // 需求量 D_i
    long long f;           // 平均每日建造成本 f_i
    long long p;           // 售價 p_i
    bool isExcluded;       // Phase 0 過濾後標記：true 代表這家店永遠不開
};

// 讀入題目後不會再變動的靜態資料
struct Constants {
    int n, m;    // 倉庫候選地點數、門市候選區域數
    int c;       // 單位距離、單位商品的補貨成本
    int s;       // 補貨模式：1 = 單中心補貨, 2 = 多中心補貨
};

// 一筆補貨紀錄：倉庫 warehouseId 送 quantity 個商品給門市 storeId
struct Shipment {
    int warehouseId;
    int storeId;
    long long quantity;
};

// 內層函式（補貨分配）的輸出
struct AllocationResult {
    long long grossMargin;   // Σ (p_i − c·d_ij) · x_ij，不含 f_i、h_j
    vector<Shipment> shipments;
};

// 外層函式（開關決策 + 爬山法）的輸出，也是整題最終答案
struct SolutionResult {
    vector<int> openWarehouses;
    vector<int> openStores;
    AllocationResult allocation;
    long long netProfit;   // = allocation.grossMargin − Σf_i(開的門市) − Σh_j(開的倉庫)
};

// 內層（組員負責）：給定目前開關狀態，算出最好的補貨分配與毛利。
// 實作在另一個檔案（BestAllocation 的本體），這裡只需要宣告讓 evaluateState 能呼叫。
AllocationResult BestAllocation(
    vector<Warehouse> warehouses,
    vector<Store> stores,
    Constants constants,
    vector<int> openWarehouses,
    vector<int> openStores
);

namespace outer_detail {

// 單位是秒；呼叫 HillClimbSolve 時傳入 4.0，即 4000 毫秒。
class TimeBudget {
    using Clock = chrono::steady_clock;
    Clock::time_point start;
    double limitSeconds;
public:
    explicit TimeBudget(double seconds)
        : start(Clock::now()), limitSeconds(seconds) {}

    double remaining() const {
        double used = chrono::duration<double>(Clock::now() - start).count();
        return limitSeconds - used;
    }
    bool expired() const { return remaining() <= 0; }
    double limit() const { return limitSeconds; }
};

// 初始選址要估計每件商品的毛利，所以外層也需要這個計算。
// 對應公式：p_i - c * (|u_j - x_i| + |v_j - y_i|)。
long long unitProfit(const Warehouse& warehouse, const Store& store, int c) {
    long long dx = warehouse.ux - store.sx;
    long long dy = warehouse.uy - store.sy;
    if (dx < 0) dx = -dx;
    if (dy < 0) dy = -dy;
    return store.p - c * (dx + dy);
}

// 只要開著就要付固定成本，就算內層沒有安排任何補貨也要扣。
long long fixedCost(const vector<Warehouse>& warehouses,
                    const vector<Store>& stores,
                    const vector<bool>& warehouseOn,
                    const vector<bool>& storeOn) {
    long long cost = 0;
    for (int j = 0; j < static_cast<int>(warehouses.size()); ++j)
        if (warehouseOn[j]) cost += warehouses[j].h;
    for (int i = 0; i < static_cast<int>(stores.size()); ++i)
        if (storeOn[i]) cost += stores[i].f;
    return cost;
}

// 以下 Candidate 只用來選出初始開關，不是正式補貨紀錄 Shipment。
struct Candidate {
    int storeIndex;     // 門市在 stores 裡的位置，不是門市 id。
    long long quantity; // 估計可供應數量。
    long long net;      // 估計店家貢獻，已扣 f_i，尚未扣倉庫 h_j。
};

bool betterCandidate(const Candidate& a, const Candidate& b) {
    // 優先考慮「平均每占用一單位容量，淨貢獻較高」的門市。
    // 比較 a.net / a.quantity 與 b.net / b.quantity，改用交叉相乘。
    long long left = a.net * b.quantity;
    long long right = b.net * a.quantity;
    if (left != right) return left > right;
    if (a.net != b.net) return a.net > b.net;
    return a.storeIndex < b.storeIndex;
}

// 第一階段：貪婪生成初始開關。
// 每輪挑選新增淨利估計值最高的「倉庫＋一批門市」。
// 這裡雖然估計供貨量，但不保存正式補貨紀錄；正式分配交由組員計算。
// 建構階段最多只能用掉「總時限的 80%」，留 20% 給後面 evaluateState（會呼叫
// BestAllocation）跟爬山迴圈用，避免把時間整個用光、導致第一次評分都來不及跑完。
const double CONSTRUCTION_RESERVE_RATIO = 0.2;

bool canKeepConstructing(const TimeBudget& budget) {
    return budget.remaining() > CONSTRUCTION_RESERVE_RATIO * budget.limit();
}

void generateInitialState(const vector<Warehouse>& warehouses,
                          const vector<Store>& stores,
                          const Constants& constants,
                          vector<bool>& warehouseOn,
                          vector<bool>& storeOn,
                          const TimeBudget& budget) {
    int n = static_cast<int>(warehouses.size());
    int m = static_cast<int>(stores.size());
    warehouseOn.assign(n, false);
    storeOn.assign(m, false);

    while (canKeepConstructing(budget)) {
        int bestWarehouse = -1;
        long long bestGain = 0;
        vector<bool> bestStores(m, false);

        // 假設新增倉庫 j，試算它可以搭配哪些尚未開設的門市。
        for (int j = 0; j < n; ++j) {
            if (!canKeepConstructing(budget)) return;
            // Phase 0 排除的倉庫永遠不開。
            if (warehouses[j].isExcluded || warehouseOn[j]) continue;

            vector<Candidate> candidates;
            candidates.reserve(m);
            for (int i = 0; i < m; ++i) {
                // Phase 0 排除的門市也不能加入初始方案。
                if (stores[i].isExcluded || storeOn[i]) continue;

                // 先假設這家店單獨使用倉庫，用這個量計算排序分數。
                long long q = min(stores[i].D, warehouses[j].K);
                long long net = unitProfit(warehouses[j], stores[i], constants.c)
                              * q - stores[i].f;
                if (net > 0 && q > 0) candidates.push_back({i, q, net});
            }
            sort(candidates.begin(), candidates.end(), betterCandidate);

            long long remaining = warehouses[j].K;
            long long gain = -warehouses[j].h; // 先扣倉庫成本，再加各店貢獻。
            vector<bool> trialStores(m, false);

            // 排序後逐家試算，貨量不能超過倉庫剩餘容量。
            for (int k = 0; k < static_cast<int>(candidates.size()) && remaining > 0; ++k) {
                int i = candidates[k].storeIndex;
                long long q = min(stores[i].D, remaining);
                long long net = unitProfit(warehouses[j], stores[i], constants.c)
                              * q - stores[i].f;
                // 分到的貨少了，可能付不起開店成本，因此必須再檢查。
                if (net <= 0) continue;
                trialStores[i] = true;
                remaining -= q;
                gain += net;
            }
            if (gain > bestGain) {
                bestGain = gain;
                bestWarehouse = j;
                bestStores = trialStores;
            }
        }
        if (bestWarehouse == -1) break; // 沒有值得新增的組合。
        warehouseOn[bestWarehouse] = true;
        for (int i = 0; i < m; ++i)
            if (bestStores[i]) storeOn[i] = true;
    }
}

// 將內部開關轉成共用介面要求的「索引」清單（0 開始）。
// 注意：共用介面的 openWarehouses/openStores 存的是陣列索引，不是 warehouses[j].id
// 這種給人看的編號（1 開始）。BestAllocation、WriteOutput 都是直接拿這兩個清單裡的數字
// 當索引使用，存成 id 會對不上、甚至索引越界（id 可以等於 n/m，但陣列最大索引只到 n-1/m-1）。
void collectOpenIds(const vector<Warehouse>& warehouses,
                    const vector<Store>& stores,
                    const vector<bool>& warehouseOn,
                    const vector<bool>& storeOn,
                    SolutionResult& result) {
    result.openWarehouses.clear();
    result.openStores.clear();
    for (int j = 0; j < static_cast<int>(warehouses.size()); ++j)
        if (warehouseOn[j]) result.openWarehouses.push_back(j);
    for (int i = 0; i < static_cast<int>(stores.size()); ++i)
        if (storeOn[i]) result.openStores.push_back(i);
    sort(result.openWarehouses.begin(), result.openWarehouses.end());
    sort(result.openStores.begin(), result.openStores.end());
}

// 評估一組開關，回傳完整候選解：id 清單、組員的補貨結果、淨利。
SolutionResult evaluateState(const vector<Warehouse>& warehouses,
                             const vector<Store>& stores,
                             const Constants& constants,
                             const vector<bool>& warehouseOn,
                             const vector<bool>& storeOn,
                             double& maxCallSeconds) {
    auto start = chrono::steady_clock::now();
    SolutionResult result;
    collectOpenIds(warehouses, stores, warehouseOn, storeOn, result);

    // ★★★ 這裡呼叫你組員負責的內層函式 BestAllocation。★★★
    // 傳入這次開設的倉庫、門市 id 清單。
    // 組員回傳 AllocationResult，裡面包含：
    //   grossMargin：毛利，不含固定成本。
    //   shipments：完整補貨紀錄，每筆使用 warehouseId、storeId、quantity。
    // 外層不修改這些補貨紀錄，只負責保存與比較這份方案。
    result.allocation = BestAllocation(
        warehouses,
        stores,
        constants,
        result.openWarehouses,
        result.openStores
    );

    // 固定成本由外層扣一次，不能在內外層重複扣。
    result.netProfit = result.allocation.grossMargin
                     - fixedCost(warehouses, stores, warehouseOn, storeOn);

    double elapsed = chrono::duration<double>(
        chrono::steady_clock::now() - start).count();
    maxCallSeconds = max(maxCallSeconds, elapsed);
    return result;
}

bool canEvaluate(const TimeBudget& budget, double maxCallSeconds) {
    // 至少保留 0.01 秒，或過去最慢評估時間的兩倍。
    // 剩餘時間不足就不再開始下一次評估。
    // 外層不能強制中斷 BestAllocation；這是預算控制，不是硬性終止保證。
    return budget.remaining() > max(0.01, 2.0 * maxCallSeconds);
}

// index 的順序：倉庫 0..n-1，接著門市 0..m-1。
// 回傳 false 代表這個地點被 Phase 0 排除，不能嘗試翻轉。
bool canFlip(const vector<Warehouse>& warehouses,
             const vector<Store>& stores, int index) {
    int n = static_cast<int>(warehouses.size());
    if (index < n) return !warehouses[index].isExcluded;
    return !stores[index - n].isExcluded;
}

void flip(vector<bool>& warehouseOn, vector<bool>& storeOn, int index) {
    int n = static_cast<int>(warehouseOn.size());
    if (index < n) warehouseOn[index] = !warehouseOn[index];
    else storeOn[index - n] = !storeOn[index - n];
}

} // namespace outer_detail

// =====================================================================
// 外層主函式：使用你們共用的函式簽名，不增加其他參數。
// 呼叫範例：HillClimbSolve(warehouses, stores, constants, 4.0);
// 4.0 秒 = 4000 毫秒，從進入本函式本體開始計時。
// =====================================================================
SolutionResult HillClimbSolve(
    vector<Warehouse> warehouses,
    vector<Store> stores,
    Constants constants,
    double timeLimitSeconds
) {
    using namespace outer_detail;
    TimeBudget budget(timeLimitSeconds);
    int n = static_cast<int>(warehouses.size());
    int m = static_cast<int>(stores.size());

    // 全部不開是合法保底答案：兩份 id 清單、補貨紀錄都是空的，金額都是 0。
    SolutionResult best{};
    double maxCallSeconds = 0;

    // 第一階段：貪婪生成一組初始開關。
    vector<bool> warehouseOn, storeOn;
    generateInitialState(warehouses, stores, constants,
                         warehouseOn, storeOn, budget);

    // 初始方案必須交給組員的內層重新安排補貨，才能正式評分。
    // evaluateState 裡面會呼叫 BestAllocation，呼叫處已加上詳細註解。
    if (!canEvaluate(budget, maxCallSeconds)) return best;
    SolutionResult initial = evaluateState(warehouses, stores, constants,
                                          warehouseOn, storeOn, maxCallSeconds);
    if (initial.netProfit > best.netProfit) {
        best = initial;
    } else {
        // 初始方案沒有比 0 好，就改從全關方案開始爬山。
        warehouseOn.assign(n, false);
        storeOn.assign(m, false);
    }

    // 第二階段：round-robin 爬山法。
    // 候選清單只建一次（排除 Phase 0 永遠不能翻的），之後用 pointer 接著走，
    // 不是每輪都從頭重新掃過一遍；收斂條件改成「連續繞一整圈都沒有改善」。
    vector<int> moveList;
    for (int index = 0; index < n + m; ++index) {
        if (canFlip(warehouses, stores, index)) moveList.push_back(index);
    }

    if (!moveList.empty()) {
        int pointer = 0;
        int noImproveStreak = 0;

        while (noImproveStreak < static_cast<int>(moveList.size())
               && canEvaluate(budget, maxCallSeconds)) {
            int index = moveList[pointer];

            // 只翻一個開關，其餘開關保持目前狀態。
            flip(warehouseOn, storeOn, index);

            // 這裡會透過 evaluateState 呼叫組員的 BestAllocation，
            // 重新計算這次翻轉後的補貨方案與淨利。
            SolutionResult trial = evaluateState(warehouses, stores, constants,
                                                warehouseOn, storeOn, maxCallSeconds);

            if (trial.netProfit > best.netProfit) {
                // 更好才接受：id 清單、補貨紀錄、毛利、淨利一起保存。
                best = trial;
                noImproveStreak = 0;
            } else {
                // 沒更好（包含同分）就還原開關，並累計「沒改善」的連續次數。
                // best 完全不變，所以不會保存被拒絕的補貨明細。
                flip(warehouseOn, storeOn, index);
                noImproveStreak++;
            }

            pointer = (pointer + 1) % static_cast<int>(moveList.size());
        }
    }
    return best;
}
