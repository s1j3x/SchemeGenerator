import json

# --- Вспомогательные функции ---

def find_line_index(lines: list, text_to_find: str) -> int | None:
    """Находит индекс строки в списке, которая содержит заданный текст."""
    for i, line in enumerate(lines):
        if text_to_find in line:
            return i
    return None

def find_next_marker_index(lines: list, start_index: int, marker: str) -> int | None:
    """Находит индекс следующей строки с заданным маркером, начиная с start_index."""
    for i in range(start_index, len(lines)):
        if lines[i].strip() == marker:
            return i
    return None

def find_next_operation_line(lines: list, start_index: int) -> str | None:
    """Находит текст первой значащей операции после start_index."""
    for i in range(start_index + 1, len(lines)):
        line = lines[i].strip()
        if line and not line.startswith(('START_BLOCK', 'ELSE_BLOCK', 'END_BLOCK', 'CYCLE_END')):
            return line
    return None

def find_node_by_text(nodes: list, text_to_find: str) -> dict | None:
    """Находит узел в списке по его текстовому содержимому."""
    try:
        cleaned_text = text_to_find.split(":", 1)[1].strip()
        for node in nodes:
            if node['text'] == cleaned_text:
                return node
    except IndexError:
        # Если в строке нет ':', значит это может быть RETURN
        for node in nodes:
            if node['text'] == text_to_find:
                return node
    return None


def find_branch_ends(nodes: list, start_node_id: str, processed_ids: set) -> list:
    """
    Рекурсивно находит все 'висячие' концы (узлы без connections) в одной логической ветке,
    начиная со start_node_id.
    """
    if start_node_id in processed_ids:
        return []

    processed_ids.add(start_node_id)

    current_node = next((n for n in nodes if n['id'] == start_node_id), None)
    if not current_node:
        return []

    # Если у узла нет связей, и он не является 'return', то это 'висячий' конец
    if not current_node['connections']:
        if current_node['type'] != 'Начало / конец':
            return [current_node]
        else:
            return []  # 'return' не является висячим концом

    # Рекурсивно ищем концы в дочерних узлах
    branch_ends = []
    for conn in current_node['connections']:
        branch_ends.extend(find_branch_ends(nodes, conn['to_id'], processed_ids))

    return branch_ends

# --- Основная функция-компилятор ---

def compile_schema(skeleton_data: dict, sequence_data: str) -> dict:
    """
    Основная функция-компилятор.
    Принимает "скелет" от Логика и текстовую последовательность от Аналитика,
    исправляет логические ошибки и возвращает финальную, готовую к использованию структуру.
    """
    sequence_lines = [line.strip() for line in sequence_data.split('\n') if line.strip()]

    # --- Этап 1: Исправление отсутствующих выходов из циклов ---
    for func_name, nodes in skeleton_data['functions'].items():
        for node in nodes:
            if node['type'] == 'Цикл for':
                has_exit = any(conn.get('label') == 'нет' for conn in node['connections'])
                if has_exit:
                    continue

                cycle_condition_line_index = find_line_index(sequence_lines, node['text'])
                if cycle_condition_line_index is None:
                    continue

                cycle_end_line_index = find_next_marker_index(sequence_lines, cycle_condition_line_index, 'CYCLE_END')
                if cycle_end_line_index is None:
                    # Если нет CYCLE_END, возможно, это конец функции
                    # В этом случае выход из цикла ведет в никуда (к концу схемы)
                    # Пока просто пропускаем, но в будущем здесь можно добавить связь с узлом "Конец"
                    continue

                next_operation_line = find_next_operation_line(sequence_lines, cycle_end_line_index)
                if not next_operation_line:
                    continue

                target_node = find_node_by_text(nodes, next_operation_line)
                if not target_node:
                    continue

                print(f"INFO: Добавляю выход из цикла '{node['text']}' к узлу '{target_node['id']}'")
                node['connections'].append({
                    "to_id": target_node['id'],
                    "label": "нет"
                })

    # --- Этап 2 (v2): Исправление "висячих" веток if-else с учетом вложенности ---
    for func_name, nodes in skeleton_data['functions'].items():
        # Создаем виртуальный узел "Конец" для каждой функции, если его еще нет
        end_node_id = f"{func_name}_end"
        if not any(n['id'] == end_node_id for n in nodes):
            nodes.append({
                "id": end_node_id,
                "type": "Начало / конец",
                "text": "Конец",
                "connections": []
            })

        for i, node in enumerate(nodes):
            if node['type'] == 'Условие':
                condition_line_index = find_line_index(sequence_lines, node['text'])
                if condition_line_index is None:
                    continue

                # Умный поиск соответствующего END_BLOCK с учетом вложенности
                block_depth = 0
                correct_end_block_index = -1
                for j in range(condition_line_index + 1, len(sequence_lines)):
                    line = sequence_lines[j]
                    if 'START_BLOCK' in line:
                        block_depth += 1
                    elif 'END_BLOCK' in line:
                        if block_depth == 0:
                            correct_end_block_index = j
                            break
                        block_depth -= 1

                if correct_end_block_index == -1:
                    continue  # Не нашли парный END_BLOCK

                next_operation_line = find_next_operation_line(sequence_lines, correct_end_block_index)

                target_node_after_if = None
                if next_operation_line:
                    target_node_after_if = find_node_by_text(nodes, next_operation_line)

                final_target_id = target_node_after_if['id'] if target_node_after_if else end_node_id

                # Обрабатываем ветки 'да' и 'нет'
                for conn in node['connections']:
                    branch_start_id = conn['to_id']
                    ends_of_branch = find_branch_ends(nodes, branch_start_id, set())

                    for end_node in ends_of_branch:
                        # Проверяем, что узел еще не соединен
                        if not any(c['to_id'] == final_target_id for c in end_node['connections']):
                            print(f"INFO: Соединяю 'висячую' ветку '{end_node['id']}' с узлом '{final_target_id}'")
                            end_node['connections'].append({"to_id": final_target_id})

    # --- Этап 3: Соединение последних узлов с концом функции ---
    for func_name, nodes in skeleton_data['functions'].items():
        end_node_id = f"{func_name}_end"
        for node in nodes:
            # Если узел не имеет связей, не является 'return' и не является самим узлом "Конец"
            if not node['connections'] and node['type'] != 'Начало / конец' and node['id'] != end_node_id:
                print(f"INFO: Соединяю последний узел '{node['id']}' с концом функции '{end_node_id}'")
                node['connections'].append({"to_id": end_node_id})

    # --- Другие этапы исправлений ---
    # (Пока пропущено)

    return skeleton_data


def finalize_for_editor(compiled_data: dict) -> dict:
    """
    Преобразует внутреннюю структуру схемы в финальный JSON,
    совместимый с онлайн-редактором.
    """
    final_blocks = []
    final_arrows = []

    # Коэффициент для преобразования сетки в пиксели
    GRID_MULTIPLIER = 25

    # --- Шаг 1: "Расплющить" все узлы в один список и создать карту ID -> Индекс ---
    all_nodes = []
    for func_name in compiled_data['functions']:
        all_nodes.extend(compiled_data['functions'][func_name])

    node_id_to_index_map = {node['id']: i for i, node in enumerate(all_nodes)}

    # --- Шаг 2: Сгенерировать массив 'blocks' ---
    for node in all_nodes:
        block = {
            "x": node.get('grid_x', 0) * GRID_MULTIPLIER,
            "y": node.get('grid_y', 0) * GRID_MULTIPLIER,
            "text": node['text'],
            "width": 120 + len(node['text']) * 4,  # Динамическая ширина
            "height": 40,
            "type": node['type'],
            "isMenuBlock": False,
            "fontSize": 14,
            "textHeight": 14,
            "isBold": False,
            "isItalic": False,
            "textAlign": "center",
            "labelsPosition": 1
        }
        # Уменьшим размер для блоков "Начало / конец"
        if node['type'] == 'Начало / конец':
            block['width'] = 100
            block['height'] = 30

        final_blocks.append(block)

    # --- Шаг 3: Сгенерировать массив 'arrows' ---
    for i, start_node in enumerate(all_nodes):
        start_index = i

        for conn in start_node.get('connections', []):
            end_id = conn['to_id']
            if end_id not in node_id_to_index_map:
                continue  # Пропускаем, если ID не найден

            end_index = node_id_to_index_map[end_id]

            # Упрощенная логика для точек подключения
            start_connector = 2  # По умолчанию выходим снизу
            end_connector = 0  # По умолчанию входим сверху

            if start_node['type'] == 'Условие':
                # Получаем координаты дочернего узла, чтобы понять, где он
                end_node_id = conn['to_id']
                end_node = next((n for n in all_nodes if n['id'] == end_node_id), None)

                if end_node:
                    # Если дочерний узел правее родительского, то это правый коннектор
                    if end_node.get('grid_x', 0) > start_node.get('grid_x', 0):
                        start_connector = 1  # Справа
                    # Если левее - то левый
                    elif end_node.get('grid_x', 0) < start_node.get('grid_x', 0):
                        start_connector = 3  # Слева
                    # Иначе - стандартный нижний (если они на одной вертикали)
                    else:
                        start_connector = 2  # Снизу

            arrow = {
                "startIndex": start_index,
                "endIndex": end_index,
                "startConnectorIndex": start_connector,
                "endConnectorIndex": end_connector,
                "nodes": [],  # Оставляем пустым для прямых стрелок
                "counts": []
            }
            final_arrows.append(arrow)

    # --- Шаг 4: Собрать финальный объект ---
    final_schema = {
        "blocks": final_blocks,
        "arrows": final_arrows,
        "x0": 0,  # Статичные значения
        "y0": 0
    }

    return final_schema

