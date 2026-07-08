import random
import string
import csv
import os

# ---------------------------------------------------------------------------
# 1. DATABASE KAMUS BAHASA DAERAH (dimuat dari dataset milik mahasiswa)
# ---------------------------------------------------------------------------
NAMA_FILE_DATASET = "dataset rekayasa.csv"  # file harus 1 folder dengan script ini
# Format file CSV: kolom pertama = kata, kolom kedua = arti
# Baris pertama (header) boleh ada atau tidak, program otomatis mendeteksi.
# Delimiter juga otomatis dideteksi: mendukung koma (,) maupun titik koma (;).

# Dataset cadangan (dipakai HANYA kalau file CSV tidak ditemukan)
kamus_default = [
    {"kata": "Nganre",  "arti": "Makan"},
    {"kata": "Kadera", "arti": "Kursi"},
    {"kata": "Saloara", "arti": "Celana"},
    {"kata": "Rate",    "arti": "Atas"},
    {"kata": "Jangang",  "arti": "Ayam"},
    {"kata": "Pallu",  "arti": "Masak"},
    {"kata": "Bembe",  "arti": "Kambing"},
    {"kata": "Rawa",  "arti": "Bawa"},
    {"kata": "salimu",   "arti": "selimut"},
    {"kata": "Embere",    "arti": "Ember"},
]


def muat_kamus():
    """Membaca dataset kamus dari file CSV. Kalau file tidak ada, pakai dataset cadangan.

    Otomatis menangani:
    - BOM (Byte Order Mark) di awal file, yang sering muncul kalau CSV disimpan dari Excel
      (encoding dibaca dengan 'utf-8-sig' supaya BOM tidak ikut terbaca sebagai bagian data).
    - Delimiter koma (,) ATAU titik koma (;), dideteksi otomatis lewat csv.Sniffer.
    """
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), NAMA_FILE_DATASET)

    if not os.path.exists(path):
        print(f"[INFO] File '{NAMA_FILE_DATASET}' tidak ditemukan, memakai dataset bawaan.")
        return kamus_default

    # encoding "utf-8-sig" otomatis membuang BOM kalau ada, aman juga dipakai
    # untuk file tanpa BOM.
    with open(path, newline="", encoding="utf-8-sig") as f:
        contoh = f.read(2048)
        f.seek(0)

        try:
            dialect = csv.Sniffer().sniff(contoh, delimiters=",;")
            delimiter_terdeteksi = dialect.delimiter
        except csv.Error:
            # fallback kalau sniffer gagal menebak: cek manual mana yang lebih banyak muncul
            delimiter_terdeteksi = ";" if contoh.count(";") > contoh.count(",") else ","

        reader = csv.reader(f, delimiter=delimiter_terdeteksi)
        baris = list(reader)

    print(f"[INFO] Delimiter CSV terdeteksi: '{delimiter_terdeteksi}'")

    # deteksi header: kalau baris pertama bertuliskan 'kata'/'arti', lewati
    if baris and baris[0] and baris[0][0].strip().lower() == "kata":
        baris = baris[1:]

    hasil = []
    for row in baris:
        # buang cell kosong di ujung baris akibat trailing delimiter / \r sisa
        row = [c.strip() for c in row if c.strip() != ""] if len(row) < 2 else row
        if len(row) >= 2 and row[0].strip():
            hasil.append({"kata": row[0].strip().lower(), "arti": row[1].strip()})

    if not hasil:
        print("[INFO] Dataset CSV kosong atau format tidak dikenali, memakai dataset bawaan.")
        return kamus_default

    print(f"[INFO] Dataset berhasil dimuat dari '{NAMA_FILE_DATASET}' ({len(hasil)} kata).")
    return hasil


kamus = muat_kamus()

ALPHABET = string.ascii_lowercase + " '"  # gene pool

# Mutation rate SUDAH DITENTUKAN DI KODE (tidak diinput manual oleh user),
# supaya nilai mutasi konsisten dan tidak bisa "diatur-atur" untuk mengakali hasil.
DEFAULT_MUTATION_RATE = 0.1

# ---------------------------------------------------------------------------
# 2. VARIABEL STATE GLOBAL UNTUK ALGORITMA GENETIKA
# ---------------------------------------------------------------------------
target_word = None       # kata hasil pencarian (Cari Kata)
target_meaning = None

pop_size = 0              # jumlah individu dalam populasi
mutation_rate = 0.0       # peluang mutasi tiap gen (diisi otomatis dari DEFAULT_MUTATION_RATE)
population = []           # populasi kromosom sekarang (list of string)
fitness_list = []         # fitness tiap individu di populasi sekarang
mating_pool = []          # hasil seleksi roulette
offspring = []            # hasil crossover
mutated_offspring = []    # hasil mutasi

# generation = 0 artinya masih POPULASI AWAL (belum melalui satu siklus GA penuh).
# generation baru bernilai 1, 2, 3, ... setelah menu 9 (Generasi Baru) dijalankan,
# karena satu "generasi" secara definisi tugas = fitness+seleksi+crossover+mutasi+populasi baru.
generation = 0
solusi_ditemukan = False  # True kalau kata target sudah berhasil ditemukan


def label_generasi():
    """Label tampilan untuk populasi saat ini: 'POPULASI AWAL' kalau generation==0,
    atau 'GENERASI KE-N' kalau sudah melalui minimal 1 siklus GA penuh."""
    if generation == 0:
        return "POPULASI AWAL"
    return f"GENERASI KE-{generation}"


# ---------------------------------------------------------------------------
# FUNGSI-FUNGSI ALGORITMA GENETIKA
# ---------------------------------------------------------------------------
def buat_individu(panjang):
    """Membuat satu kromosom acak sepanjang 'panjang'."""
    return "".join(random.choice(ALPHABET) for _ in range(panjang))


def hitung_fitness(individu, target):
    """Fitness = jumlah karakter yang cocok posisi & huruf dengan target."""
    return sum(1 for a, b in zip(individu, target) if a == b)


def roulette_wheel_selection(pop, fitness, jumlah):
    """Seleksi roulette berdasarkan proporsi fitness."""
    total_fitness = sum(fitness)
    hasil = []

    if total_fitness == 0:
        # kalau semua fitness 0, pilih acak (uniform) supaya tidak error
        probabilitas = [1 / len(pop) for _ in pop]
        for _ in range(jumlah):
            hasil.append(random.choice(pop))
        return hasil, probabilitas

    probabilitas = [f / total_fitness for f in fitness]
    kumulatif = []
    total = 0
    for p in probabilitas:
        total += p
        kumulatif.append(total)

    for _ in range(jumlah):
        r = random.random()
        for i, batas in enumerate(kumulatif):
            if r <= batas:
                hasil.append(pop[i])
                break
    return hasil, probabilitas


def single_point_crossover(pool):
    """Crossover satu titik antar pasangan induk berurutan."""
    anak = []
    for i in range(0, len(pool) - 1, 2):
        induk1, induk2 = pool[i], pool[i + 1]
        titik = random.randint(1, len(induk1) - 1) if len(induk1) > 1 else 1
        anak1 = induk1[:titik] + induk2[titik:]
        anak2 = induk2[:titik] + induk1[titik:]
        anak.append(anak1)
        anak.append(anak2)

    # kalau jumlah ganjil, individu terakhir dibawa langsung
    if len(pool) % 2 == 1:
        anak.append(pool[-1])
    return anak


def mutasi(individu_list, rate):
    """Mutasi random reset: tiap gen punya peluang 'rate' diganti huruf acak."""
    hasil = []
    for individu in individu_list:
        gen_baru = list(individu)
        for i in range(len(gen_baru)):
            if random.random() < rate:
                gen_baru[i] = random.choice(ALPHABET)
        hasil.append("".join(gen_baru))
    return hasil


# ---------------------------------------------------------------------------
# FUNGSI-FUNGSI MENU
# ---------------------------------------------------------------------------
def menu_tampilkan_kamus():
    print("\n=== KAMUS BAHASA DAERAH ===")
    print(f"{'No':<4}{'Kata':<12}{'Arti'}")
    for i, entri in enumerate(kamus, start=1):
        print(f"{i:<4}{entri['kata']:<12}{entri['arti']}")


def menu_cari_kata():
    global target_word, target_meaning
    kata = input("Masukkan kata yang dicari: ").strip().lower()
    ditemukan = next((e for e in kamus if e["kata"] == kata), None)

    if ditemukan:
        target_word = ditemukan["kata"]
        target_meaning = ditemukan["arti"]
        print(f"Kata ditemukan -> '{target_word}' artinya: {target_meaning}")
        print("Kata ini akan dijadikan TARGET untuk Algoritma Genetika.")
    else:
        print("Kata tidak ditemukan dalam kamus.")
        print("Silakan pilih kata yang ada di menu 'Tampilkan Kamus' terlebih dahulu.")


def menu_jalankan_ga():
    global pop_size, mutation_rate, population, fitness_list, generation
    global mating_pool, offspring, mutated_offspring, solusi_ditemukan

    if not target_word:
        print("Belum ada kata target. Silakan gunakan menu 'Cari Kata' dahulu.")
        return

    try:
        pop_size = int(input("Masukkan jumlah populasi (mis. 6): "))
    except ValueError:
        print("Input tidak valid, menggunakan nilai default (populasi=6)")
        pop_size = 6

    # Mutation rate TIDAK diinput manual lagi -> pakai nilai tetap dari kode.
    mutation_rate = DEFAULT_MUTATION_RATE
    print(f"Mutation rate otomatis menggunakan nilai tetap dari program: {mutation_rate}")

    panjang = len(target_word)

    print(f"\nMasukkan {pop_size} kromosom, masing-masing HARUS")
    print(f"terdiri dari {panjang} karakter (sepanjang kata target '{target_word}').")
    population = []
    for i in range(1, pop_size + 1):
        while True:
            ind = input(f"Kromosom individu {i}: ").strip().lower()
            if len(ind) == panjang:
                population.append(ind)
                break
            print(f"  Panjang harus {panjang} karakter, coba lagi.")

    # generation = 0 -> ini masih POPULASI AWAL, BUKAN "Generasi ke-1".
    # "Generasi ke-1" baru resmi ada setelah 1 siklus penuh GA selesai (menu 9).
    generation = 0
    solusi_ditemukan = False
    fitness_list = [hitung_fitness(ind, target_word) for ind in population]
    mating_pool = []
    offspring = []
    mutated_offspring = []

    print(f"\nAlgoritma Genetika dimulai untuk mencari kata target: '{target_word}'")
    print(f"Panjang kromosom : {panjang}")
    print(f"Ukuran populasi  : {pop_size}")
    print(f"Mutation rate    : {mutation_rate}")
    print(f"\n{label_generasi()} berhasil dibuat.")
    print("Silakan lanjut ke menu 4 (Tampilkan Populasi) untuk melihat hasilnya,")
    print("lalu ikuti menu 5 s/d 9 secara berurutan untuk menghasilkan Generasi ke-1.")


def menu_tampilkan_populasi():
    if not population:
        print("Populasi belum dibuat. Jalankan menu 3 terlebih dahulu.")
        return
    print(f"\n=== POPULASI - {label_generasi()} ===")
    for i, ind in enumerate(population, start=1):
        print(f"Individu {i}: '{ind}'")


def menu_hasil_fitness():
    global fitness_list
    if not population:
        print("Populasi belum dibuat. Jalankan menu 3 terlebih dahulu.")
        return

    fitness_list = [hitung_fitness(ind, target_word) for ind in population]
    print(f"\n=== PERHITUNGAN FITNESS - {label_generasi()} ===")
    print(f"Target : '{target_word}'")
    for i, (ind, f) in enumerate(zip(population, fitness_list), start=1):
        print(f"Individu {i}: '{ind}'  -> fitness = {f}/{len(target_word)}")

    terbaik = max(fitness_list)
    idx = fitness_list.index(terbaik)
    print(f"\nFitness terbaik saat ini: '{population[idx]}' dengan fitness {terbaik}")

    if population[idx] == target_word:
        print(">>> Kromosom sudah sama persis dengan target sejak awal. <<<")
        print(">>> Catatan: tetap lanjutkan menu 6-9 agar 'Generasi ke-1' resmi terbentuk")
        print(">>> sesuai definisi tugas (fitness+seleksi+crossover+mutasi+populasi baru). <<<")


def menu_seleksi_roulette():
    global mating_pool
    if not fitness_list:
        print("Fitness belum dihitung. Jalankan menu 5 terlebih dahulu.")
        return

    if solusi_ditemukan:
        print(f">>> Kata target '{target_word}' SUDAH DITEMUKAN pada generasi ke-{generation}. <<<")
        print(">>> Tidak perlu mengulang seleksi lagi. Gunakan menu 2 untuk kata baru, atau menu 10 untuk keluar. <<<")
        return

    hasil, probabilitas = roulette_wheel_selection(population, fitness_list, pop_size)
    mating_pool = hasil

    print(f"\n=== SELEKSI ROULETTE - {label_generasi()} ===")
    total_fitness = sum(fitness_list)
    for i, (ind, f) in enumerate(zip(population, fitness_list), start=1):
        p = (f / total_fitness * 100) if total_fitness > 0 else (100 / len(population))
        print(f"Individu {i}: '{ind}'  fitness={f}  peluang terpilih={p:.2f}%")

    print("\nHasil individu yang terpilih menjadi induk (mating pool):")
    for i, ind in enumerate(mating_pool, start=1):
        print(f"Induk {i}: '{ind}'")


def menu_crossover():
    global offspring
    if not mating_pool:
        print("Mating pool belum ada. Jalankan menu 6 (Seleksi Roulette) terlebih dahulu.")
        return

    offspring = single_point_crossover(mating_pool)
    print(f"\n=== CROSS OVER (Single Point) - {label_generasi()} ===")
    for i in range(0, len(mating_pool) - 1, 2):
        print(f"Induk: '{mating_pool[i]}' x '{mating_pool[i+1]}'")
    print("\nHasil offspring (anak) setelah crossover:")
    for i, anak in enumerate(offspring, start=1):
        print(f"Anak {i}: '{anak}'")


def menu_mutasi():
    global mutated_offspring
    if not offspring:
        print("Offspring belum ada. Jalankan menu 7 (Cross Over) terlebih dahulu.")
        return

    mutated_offspring = mutasi(offspring, mutation_rate)
    print(f"\n=== MUTASI - {label_generasi()} ===")
    print(f"Mutation rate: {mutation_rate}")
    for i, (sebelum, sesudah) in enumerate(zip(offspring, mutated_offspring), start=1):
        tanda = "  <-- berubah" if sebelum != sesudah else ""
        print(f"Anak {i}: '{sebelum}' -> '{sesudah}'{tanda}")


def menu_generasi_baru():
    global population, fitness_list, generation, mating_pool, offspring, mutated_offspring, solusi_ditemukan

    if not mutated_offspring:
        print("Belum ada hasil mutasi. Jalankan menu 8 (Mutasi) terlebih dahulu.")
        return

    # --- ELITISM ---
    # Simpan individu TERBAIK dari populasi generasi sebelumnya (sebelum diganti),
    # supaya fitness terbaik tidak pernah hilang / turun antar generasi.
    elite_individu = population[fitness_list.index(max(fitness_list))]
    elite_fitness = max(fitness_list)

    populasi_baru = mutated_offspring[:]
    fitness_baru = [hitung_fitness(ind, target_word) for ind in populasi_baru]
    idx_terlemah = fitness_baru.index(min(fitness_baru))

    print(f"\n[ELITISM] Individu terbaik generasi sebelumnya: '{elite_individu}' (fitness={elite_fitness})")
    if elite_fitness > fitness_baru[idx_terlemah]:
        print(f"Dipertahankan ke generasi baru, menggantikan individu terlemah "
              f"'{populasi_baru[idx_terlemah]}' (fitness={fitness_baru[idx_terlemah]}).")
        populasi_baru[idx_terlemah] = elite_individu
    else:
        print("Generasi baru sudah punya individu setara/lebih baik, elitism tidak perlu mengganti apa pun.")

    population = populasi_baru
    # generation bertambah DI SINI karena satu siklus GA penuh baru saja selesai
    # (fitness -> seleksi -> crossover -> mutasi -> populasi baru).
    # Populasi awal (generation=0) sekarang resmi menjadi Generasi ke-1 (generation=1).
    generation += 1
    fitness_list = [hitung_fitness(ind, target_word) for ind in population]

    print(f"\n=== GENERASI BARU TERBENTUK: GENERASI KE-{generation} ===")
    for i, (ind, f) in enumerate(zip(population, fitness_list), start=1):
        print(f"Individu {i}: '{ind}'  fitness = {f}/{len(target_word)}")

    terbaik = max(fitness_list)
    idx = fitness_list.index(terbaik)
    print(f"\nFitness terbaik generasi ini: '{population[idx]}' = {terbaik}/{len(target_word)}")

    if population[idx] == target_word:
        solusi_ditemukan = True
        print(">>> SOLUSI DITEMUKAN! Algoritma Genetika berhasil menemukan kata target. <<<")
        print(f">>> Kata target '{target_word}' ditemukan pada GENERASI KE-{generation}. <<<")
        print(">>> Proses pencarian SELESAI. Tidak perlu mengulang menu 6-9 lagi. <<<")
        print(">>> Silakan lanjut ke menu 2 untuk mencari kata lain, atau menu 10 untuk keluar. <<<")
    else:
        # reset pool sementara supaya user mengulang siklus seleksi->crossover->mutasi->generasi baru
        mating_pool = []
        offspring = []
        mutated_offspring = []
        print(f"\nSilakan ulangi menu 6 (Seleksi Roulette) untuk melanjutkan ke Generasi ke-{generation + 1}.")


# ---------------------------------------------------------------------------
# 3. PROGRAM UTAMA (MENU)
# ---------------------------------------------------------------------------
def tampilkan_menu():
    print("\n" + "=" * 55)
    print(" PROGRAM GENETIC ALGORITHM - KAMUS BAHASA DAERAH")
    print("=" * 55)
    print("1. Tampilkan Kamus")
    print("2. Cari Kata")
    print("3. Jalankan Algoritma Genetika")
    print("4. Tampilkan Populasi")
    print("5. Hasil Fitness")
    print("6. Seleksi Roulette")
    print("7. Cross Over")
    print("8. Mutasi")
    print("9. Generasi Baru")
    print("10. Keluar")


def main():
    while True:
        tampilkan_menu()
        pilihan = input("Pilih menu (1-10): ").strip()

        if pilihan == "1":
            menu_tampilkan_kamus()
        elif pilihan == "2":
            menu_cari_kata()
        elif pilihan == "3":
            menu_jalankan_ga()
        elif pilihan == "4":
            menu_tampilkan_populasi()
        elif pilihan == "5":
            menu_hasil_fitness()
        elif pilihan == "6":
            menu_seleksi_roulette()
        elif pilihan == "7":
            menu_crossover()
        elif pilihan == "8":
            menu_mutasi()
        elif pilihan == "9":
            menu_generasi_baru()
        elif pilihan == "10":
            print("Terima kasih. Program selesai.")
            break
        else:
            print("Pilihan tidak valid, silakan pilih 1-10.")


if __name__ == "__main__":
    main()