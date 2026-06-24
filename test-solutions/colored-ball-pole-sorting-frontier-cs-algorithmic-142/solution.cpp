#include <bits/stdc++.h>
using namespace std;

int n, m;
vector<vector<int>> pole;
vector<pair<int, int>> ops;

void move_ball(int from, int to) {
    int ball = pole[from].back();
    pole[from].pop_back();
    pole[to].push_back(ball);
    ops.emplace_back(from, to);
}

int count_low(int p, int mid) {
    int result = 0;
    for (int color : pole[p]) {
        if (color <= mid) result++;
    }
    return result;
}

int count_high(int p, int mid) {
    return (int)pole[p].size() - count_low(p, mid);
}

void move_repeat(int from, int to, int count) {
    while (count-- > 0) move_ball(from, to);
}

void partition_pair_to_left(int left_pole, int right_pole, int mid) {
    int spare = n + 1;
    int left_low = count_low(left_pole, mid);

    move_repeat(right_pole, spare, left_low);

    while (!pole[left_pole].empty()) {
        if (pole[left_pole].back() <= mid) {
            move_ball(left_pole, right_pole);
        } else {
            move_ball(left_pole, spare);
        }
    }

    move_repeat(right_pole, left_pole, left_low);
    move_repeat(spare, left_pole, m - left_low);
    move_repeat(right_pole, spare, m - left_low);
    move_repeat(left_pole, right_pole, m - left_low);

    while (!pole[spare].empty()) {
        if ((int)pole[left_pole].size() == m || pole[spare].back() > mid) {
            move_ball(spare, right_pole);
        } else {
            move_ball(spare, left_pole);
        }
    }
}

void partition_pair_to_right(int left_pole, int right_pole, int mid) {
    int spare = n + 1;
    int right_high = count_high(right_pole, mid);

    move_repeat(left_pole, spare, right_high);

    while (!pole[right_pole].empty()) {
        if (pole[right_pole].back() > mid) {
            move_ball(right_pole, left_pole);
        } else {
            move_ball(right_pole, spare);
        }
    }

    move_repeat(left_pole, right_pole, right_high);
    move_repeat(spare, right_pole, m - right_high);
    move_repeat(left_pole, spare, m - right_high);
    move_repeat(right_pole, left_pole, m - right_high);

    while (!pole[spare].empty()) {
        if ((int)pole[right_pole].size() == m || pole[spare].back() <= mid) {
            move_ball(spare, left_pole);
        } else {
            move_ball(spare, right_pole);
        }
    }
}

void solve_interval(int left, int right) {
    if (left == right) return;

    int mid = (left + right) / 2;
    vector<char> paired(n + 2, 0);

    for (int i = left; i <= mid; ++i) {
        if (paired[i]) continue;
        for (int j = mid + 1; j <= right; ++j) {
            if (paired[j]) continue;

            int low_total = count_low(i, mid) + count_low(j, mid);
            if (low_total >= m) {
                partition_pair_to_left(i, j, mid);
                paired[i] = 1;
            } else {
                partition_pair_to_right(i, j, mid);
                paired[j] = 1;
            }
        }
    }

    solve_interval(left, mid);
    solve_interval(mid + 1, right);
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    if (!(cin >> n >> m)) return 0;
    pole.assign(n + 2, {});
    for (int i = 1; i <= n; ++i) {
        pole[i].reserve(m);
        for (int j = 0; j < m; ++j) {
            int color;
            cin >> color;
            pole[i].push_back(color);
        }
    }
    pole[n + 1].reserve(m);
    ops.reserve(900000);

    solve_interval(1, n);

    cout << ops.size() << '\n';
    for (auto [from, to] : ops) cout << from << ' ' << to << '\n';
    return 0;
}
