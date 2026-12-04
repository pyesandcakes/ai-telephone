"""Encode every caption token in bounded CLIP windows; never silently drop its ending."""


def prompt_arguments(pipe, prompt, device):
    import torch
    tokenizer = pipe.tokenizer
    ids = tokenizer(prompt, add_special_tokens=False, truncation=False, verbose=False).input_ids
    width = tokenizer.model_max_length
    capacity = width - tokenizer.num_special_tokens_to_add(pair=False)
    if capacity < 1:
        raise ValueError('Invalid image text encoder token limit')
    metadata = {'policy': 'clip-windows-v1', 'content_tokens': len(ids),
                'window_tokens': width, 'windows': max(1, (len(ids)+capacity-1)//capacity)}
    if len(ids) <= capacity:
        return {'prompt': prompt}, metadata
    batches, masks = [], []
    for start in range(0, len(ids), capacity):
        window = tokenizer.build_inputs_with_special_tokens(ids[start:start+capacity])
        padding = width-len(window)
        batches.append(window+[tokenizer.pad_token_id]*padding)
        masks.append([1]*len(window)+[0]*padding)
    tokens = torch.tensor(batches, dtype=torch.long, device=device)
    mask = torch.tensor(masks, dtype=torch.long, device=device)
    with torch.no_grad():
        embeddings = pipe.text_encoder(tokens, attention_mask=mask if getattr(pipe.text_encoder.config, 'use_attention_mask', False) else None)[0]
    embeddings = embeddings.reshape(1, len(batches)*width, embeddings.shape[-1])
    return {'prompt_embeds': embeddings}, metadata
